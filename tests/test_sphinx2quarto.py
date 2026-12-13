"""Unit tests for sphinx2quarto."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from sphinx2quarto.converter import convert_sphinx
from sphinx2quarto.toctree import parse_toctree_entries


class TestSphinx2Quarto(unittest.TestCase):
    def test_end_to_end_sphinx_to_quarto_and_render(self) -> None:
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
            convert_sphinx(src, out_dir)

            self.assertTrue((out_dir / "_quarto.yml").exists())
            self.assertTrue((out_dir / "C01.qmd").exists())
            self.assertTrue((out_dir / "C01" / "_S01.qmd").exists())

            sec_text = (out_dir / "C01" / "_S01.qmd").read_text(encoding="utf-8")
            self.assertIn("## Section One", sec_text)
            self.assertNotIn("::: index", sec_text)
            self.assertIn("[chap one](C01.qmd#chap_one)", sec_text)
            self.assertIn("```lean", sec_text)

            quarto_bin = shutil.which("quarto") or str(Path.home() / ".local" / "bin" / "quarto")
            if Path(quarto_bin).exists():
                subprocess.run([quarto_bin, "render"], cwd=out_dir, check=True)
                self.assertTrue((out_dir / "_book" / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
