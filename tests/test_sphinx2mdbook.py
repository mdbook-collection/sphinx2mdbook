"""Unit tests for sphinx2mdbook."""

from __future__ import annotations

import tomllib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from sphinx2mdbook.converter import convert_sphinx
from sphinx2mdbook.toctree import parse_toctree_entries


class TestSphinx2MdBook(unittest.TestCase):
    def test_end_to_end_sphinx_to_mdbook_and_build(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source"
            (src / "C01").mkdir(parents=True)
            (src / "conf.py").write_text(
                'project = "Sample Sphinx Book"\nauthor = "Alice, Bob"\n',
                encoding="utf-8",
            )
            (src / "index.rst").write_text(
                "Sample Sphinx Book\n==================\n\n.. toctree::\n   :numbered:\n\n   C01\n",
                encoding="utf-8",
            )
            (src / "C01.rst").write_text(
                ".. _chap_one:\n\nChapter One\n===========\n\nIntro text.\n\n.. include:: C01/S01.inc\n",
                encoding="utf-8",
            )
            (src / "C01" / "S01.inc").write_text(
                "Section One\n-----------\n\nSee :numref:`chap_one`.\n\n.. index:: lean\n\n.. code-block:: lean\n\n   #check Nat\n",
                encoding="utf-8",
            )

            entries = parse_toctree_entries(src / "index.rst")
            self.assertEqual(len(entries), 1)
            self.assertEqual(len(entries[0].includes), 1)

            out_dir = root / "out"
            convert_sphinx(src, out_dir, depth=1)

            book = tomllib.loads((out_dir / "book.toml").read_text())["book"]
            self.assertEqual(book["authors"], ["Alice", "Bob"])
            src = out_dir / book["src"]
            self.assertIn("- [Chapter One](C01.md)", (src / "SUMMARY.md").read_text())
            self.assertFalse((src / "C01").exists())
            sec_text = (src / "C01.md").read_text()
            self.assertIn("## Section One", sec_text)
            self.assertNotIn("::: index", sec_text)
            self.assertIn("[chap one](C01.md#chap_one)", sec_text)
            self.assertIn("```lean", sec_text)
            subprocess.run(["mdbook", "build"], cwd=out_dir, check=True)
            html = (out_dir / "book" / "C01.html").read_text()
            self.assertIn('id="chap_one"', html)
            self.assertIn('href="C01.html#chap_one"', html)
            self.assertIn("#check Nat", html)

    def test_split_headings_and_forward_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source"
            src.mkdir()
            (src / "conf.py").write_text('project = "Sample"\n')
            (src / "index.rst").write_text(".. toctree::\n   :caption: Foundations\n\n   one\n   two\n")
            (src / "one.rst").write_text(
                "First\n=====\n\nSee :ref:`later`.\n\n"
                "Start\n-----\n\nBody.\n\nMore\n~~~~\n\n.. code-block:: text\n\n   ## Example\n"
            )
            (src / "two.rst").write_text("Two\n===\n\n.. _later:\n\nSecond\n------\n\nSee :doc:`one`.\n")
            convert_sphinx(src, root / "out", depth=3)
            dest = root / "out/src"
            summary = (dest / "SUMMARY.md").read_text()
            self.assertIn("# Foundations", summary)
            self.assertIn("    - [More](one/start/more.md)", summary)
            self.assertIn("[later](../two/later.md#later)", (dest / "one/index.md").read_text())
            self.assertIn("## Example", (dest / "one/start/more.md").read_text())
            self.assertIn("[one](../one/index.md)", (dest / "two/later.md").read_text())
            subprocess.run(["mdbook", "build", str(dest.parent)], check=True)

    def test_nested_chapter_with_figures_and_literal_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source"
            (src / "part").mkdir(parents=True)
            (src / "figures").mkdir()
            (src / "figures" / "graph.png").write_bytes(b"image")
            (src / "conf.py").write_text('project = "Test"\nlanguage = "zh_CN"\nraise Exception()')
            (src / "index.rst").write_text(".. toctree::\n\n   第一章 <part/one.rst>\n   two\n")
            (src / "two.rst").write_text(".. _target:\n\nTwo\n===\n")
            (src / "part/one.rst").write_text(
                "One\n===\n\n.. include:: intro.inc\n\nAfter the example.\n"
            )
            (src / "part/intro.inc").write_text(
                "Intro\n-----\n\n:ref:`第二章 <target>` and :math:`x_1`.\n\n"
                ".. image:: /figures/graph.*\n\n.. literalinclude:: /example.lean\n"
                "   :language: lean\n   :start-after: START\n   :end-before: END\n"
            )
            (src / "example.lean").write_text("START\n#check Bool\nEND")
            convert_sphinx(src, root / "out")
            dest = root / "out" / "src"
            self.assertIn("[第一章](part/one/index.md)", (dest / "SUMMARY.md").read_text())
            self.assertIn("  - [Intro](part/one/intro.md)", (dest / "SUMMARY.md").read_text())
            section = (dest / "part/one/intro.md").read_text()
            self.assertLess(section.index("# Intro"), section.index("After"))
            self.assertIn("[第二章](../../two.md#target)", section)
            self.assertIn(r"\\(x\_1\\)", section)
            self.assertIn("../../figures/graph.png", section)
            self.assertIn("```lean\n#check Bool", section)
            self.assertNotIn("START", section)


if __name__ == "__main__":
    unittest.main()
