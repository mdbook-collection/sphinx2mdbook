"""Convert a Sphinx project into a Quarto Book directory."""

from __future__ import annotations

import shutil
from pathlib import Path

from sphinx2quarto.adapters import resolve_adapter
from sphinx2quarto.config import SphinxConfig, load_sphinx_config
from sphinx2quarto.rst import find_pandoc, rst_to_qmd, shift_headings
from sphinx2quarto.toctree import collect_labels, parse_toctree_entries


def _yaml_quote(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _render_quarto_yml(config: SphinxConfig, chapter_files: list[str]) -> str:
    lines = [
        "project:",
        "  type: book",
        "",
        "book:",
        f"  title: {_yaml_quote(config.title)}",
    ]
    if len(config.authors) == 1:
        lines.append(f"  author: {_yaml_quote(config.authors[0])}")
    elif len(config.authors) > 1:
        lines.append("  author:")
        for a in config.authors:
            lines.append(f"    - {_yaml_quote(a)}")
    lines.append("  chapters:")
    for ch in chapter_files:
        lines.append(f"    - {ch}")
    lines.extend([
        "",
        "format:",
        "  html:",
        "    theme: cosmo",
        "    toc: true",
    ])
    return "\n".join(lines) + "\n"


def _copy_figures(source_dir: Path, output_dir: Path) -> None:
    for folder_name in ("figures", "images", "_images"):
        src = source_dir / folder_name
        if src.is_dir():
            shutil.copytree(src, output_dir / folder_name, dirs_exist_ok=True)


def convert_sphinx(source_dir: Path, output_dir: Path) -> None:
    """Convert a Sphinx `source_dir` (containing `conf.py` and `index.rst`) to a Quarto Book."""
    source_dir = source_dir.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    config = load_sphinx_config(source_dir)
    adapter = resolve_adapter(config, source_dir)
    pandoc_bin = find_pandoc()

    index_rst = source_dir / "index.rst"
    if not index_rst.exists():
        raise FileNotFoundError(f"index.rst not found in {source_dir}")

    entries = parse_toctree_entries(index_rst, suffix=config.source_suffix)
    labels = collect_labels(entries)

    # Generate index.qmd from index.rst (without toctree directives)
    raw_index = index_rst.read_text(encoding="utf-8")
    # Strip `.. toctree::` blocks from index.rst
    cleaned_index_lines: list[str] = []
    in_toc = False
    toc_indent = 0
    for line in raw_index.splitlines():
        s = line.strip()
        if not in_toc:
            if s == ".. toctree::":
                in_toc = True
                toc_indent = len(line) - len(line.lstrip())
                continue
            cleaned_index_lines.append(line)
        else:
            if s and (len(line) - len(line.lstrip())) <= toc_indent:
                in_toc = False
                if s == ".. toctree::":
                    in_toc = True
                    toc_indent = len(line) - len(line.lstrip())
                    continue
                cleaned_index_lines.append(line)

    index_qmd = rst_to_qmd("\n".join(cleaned_index_lines), "index.qmd", labels, pandoc_bin=pandoc_bin)
    if index_qmd.startswith("# "):
        first_nl = index_qmd.find("\n")
        first_line = index_qmd[:first_nl] if first_nl != -1 else index_qmd
        if ".unnumbered" not in first_line:
            rest = index_qmd[first_nl:] if first_nl != -1 else ""
            index_qmd = f"{first_line} {{.unnumbered}}{rest}"
    else:
        index_qmd = f"# {config.title} {{.unnumbered}}\n\n{index_qmd}"
    (output_dir / "index.qmd").write_text(index_qmd, encoding="utf-8")

    chapter_files = ["index.qmd"]

    for entry in entries:
        chap_qmd = f"{entry.docname}.qmd"
        chap_raw = entry.path.read_text(encoding="utf-8")
        chap_intro = rst_to_qmd(chap_raw, chap_qmd, labels, pandoc_bin=pandoc_bin, strip_includes=True)

        chunks = [chap_intro.rstrip()] if chap_intro.strip() else []
        if entry.includes:
            sec_dir = Path(entry.docname)
            for inc_path in entry.includes:
                inc_raw = inc_path.read_text(encoding="utf-8")
                inc_qmd = rst_to_qmd(inc_raw, chap_qmd, labels, pandoc_bin=pandoc_bin, strip_includes=False)
                inc_qmd = shift_headings(inc_qmd, 2)
                inc_rel = (sec_dir / f"_{inc_path.stem}.qmd").as_posix()
                inc_full = output_dir / inc_rel
                inc_full.parent.mkdir(parents=True, exist_ok=True)
                inc_full.write_text(inc_qmd, encoding="utf-8")
                chunks.append(f"{{{{< include {inc_rel} >}}}}")

        chap_text = "\n\n".join(chunks).rstrip() + "\n"
        chap_text = adapter.transform_chapter(chap_text, entry)
        out_chap = output_dir / chap_qmd
        out_chap.parent.mkdir(parents=True, exist_ok=True)
        out_chap.write_text(chap_text, encoding="utf-8")
        chapter_files.append(chap_qmd)

    quarto_yml = _render_quarto_yml(config, chapter_files)
    (output_dir / "_quarto.yml").write_text(quarto_yml, encoding="utf-8")
    _copy_figures(source_dir, output_dir)
