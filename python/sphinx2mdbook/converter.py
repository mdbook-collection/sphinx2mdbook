"""Convert a Sphinx project to an mdBook source tree."""

from __future__ import annotations

import json
import re
from pathlib import Path

from sphinx2mdbook.adapters import resolve_adapter
from sphinx2mdbook.config import load_sphinx_config
from sphinx2mdbook.pages import split, write_pages
from sphinx2mdbook.rst import find_pandoc, rst_to_md
from sphinx2mdbook.toctree import collect_labels, parse_toctree_entries


def _without_toctrees(text: str) -> str:
    return re.sub(r"(?m)^\.\.\s+toctree::[ \t]*\n(?:[ \t].*\n?|\n)*", "", text)


def convert_sphinx(source_dir: Path, output_dir: Path, *, language: str | None = None,
                   title: str | None = None, depth: int = 2) -> None:
    if depth < 1:
        raise ValueError("Depth must be positive")
    source_dir = source_dir.resolve()
    config = load_sphinx_config(source_dir)
    adapter = resolve_adapter(config, source_dir)
    pandoc = find_pandoc()
    index = source_dir / f"index{config.source_suffix}"
    entries = parse_toctree_entries(index, suffix=config.source_suffix)
    labels = collect_labels(entries)
    src = output_dir / "src"
    src.mkdir(parents=True, exist_ok=True)

    def render(path: Path, current: str, text: str, level: int = 1) -> str:
        return rst_to_md(text, current, labels, pandoc, source_dir, path,
                         config.highlight_language, level, src)

    book_title = title or config.title
    intro = render(index, "index.md", _without_toctrees(index.read_text(encoding="utf-8")))
    if not intro.startswith("# "):
        intro = f"# {book_title}\n\n{intro}"
    elif title:
        intro = re.sub(r"^# [^\n]+", lambda _: f"# {title}", intro)
    pages = split("index.md", book_title, intro, 1)
    parts_by_doc = {f"{e.docname}.md": e.part for e in entries if e.part}

    for entry in entries:
        chapter = f"{entry.docname}.md"
        parts = re.split(r"(?m)^\.\.[ \t]+include::[ \t]+.+$", entry.path.read_text(encoding="utf-8"))
        chunks = [render(entry.path, chapter, parts[0])]
        for inc, after in zip(entry.includes, parts[1:], strict=True):
            chunks.append(render(inc, chapter, inc.read_text(encoding="utf-8"), 2))
            chunks.append(render(entry.path, chapter, after))

        body = adapter.transform_chapter("\n\n".join(c.strip() for c in chunks if c.strip()) + "\n", entry)
        heading = re.search(r"(?m)^# (.+?)(?: \{#[^}]+\})?$", body)
        name = entry.title or (heading[1] if heading else entry.docname)
        pages.extend(split(chapter, name, body, depth))

    write_pages(src, pages, parts_by_doc)
    settings = {
        "title": book_title,
        "authors": config.authors,
        "language": language or config.language,
        "src": "src",
    }
    lines = ["[book]", *(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in settings.items()),
             "", "[output.html]", "mathjax-support = true", ""]
    (output_dir / "book.toml").write_text("\n".join(lines), encoding="utf-8")
