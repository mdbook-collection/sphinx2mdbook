"""Convert a Sphinx project to an mdBook source tree."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from sphinx2mdbook.adapters import resolve_adapter
from sphinx2mdbook.config import load_sphinx_config
from sphinx2mdbook.rst import find_pandoc, rst_to_md
from sphinx2mdbook.toctree import collect_labels, parse_toctree_entries


def _without_toctrees(text: str) -> str:
    return re.sub(r"(?m)^\.\.\s+toctree::[ \t]*\n(?:[ \t].*\n?|\n)*", "", text)


def convert_sphinx(source_dir: Path, output_dir: Path, *, language: str | None = None,
                   title: str | None = None) -> None:
    source_dir = source_dir.resolve()
    config = load_sphinx_config(source_dir)
    adapter = resolve_adapter(config, source_dir)
    pandoc = find_pandoc()
    index = source_dir / f"index{config.source_suffix}"
    entries = parse_toctree_entries(index, suffix=config.source_suffix)
    labels = collect_labels(entries)
    src = output_dir / "src"
    src.mkdir(parents=True, exist_ok=True)
    for folder in ("figures", "images", "_images", "_static"):
        if (source_dir / folder).is_dir():
            shutil.copytree(source_dir / folder, src / folder, dirs_exist_ok=True)

    def render(path: Path, current: str, text: str, level: int = 1) -> str:
        return rst_to_md(text, current, labels, pandoc, source_dir, path,
                         config.highlight_language, level, src)

    book_title = title or config.title
    intro = render(index, "index.md", _without_toctrees(index.read_text(encoding="utf-8")))
    if not intro.startswith("# "):
        intro = f"# {book_title}\n\n{intro}"
    elif title:
        intro = re.sub(r"^# [^\n]+", lambda _: f"# {title}", intro)
    (src / "index.md").write_text(intro, encoding="utf-8")
    def label(value: str) -> str:
        return value.replace("\n", " ").replace("[", r"\[").replace("]", r"\]")

    summary = ["# Summary", "", f"[{label(book_title)}](index.md)", ""]

    for entry in entries:
        chapter = f"{entry.docname}.md"
        target = src / chapter
        target.parent.mkdir(parents=True, exist_ok=True)
        # mdBook resolves include paths relative to the chapter. Links inside a
        # fragment are resolved relative to that same chapter after expansion.
        parts = re.split(r"(?m)^\.\.[ \t]+include::[ \t]+.+$", entry.path.read_text(encoding="utf-8"))
        chunks = [render(entry.path, chapter, parts[0])]
        fragments = set()
        for inc, after in zip(entry.includes, parts[1:], strict=True):
            name = inc.stem
            suffix = 2
            while name.casefold() in fragments:
                name = f"{inc.stem}-{suffix}"
                suffix += 1
            fragments.add(name.casefold())
            fragment = target.with_suffix("") / f"_{name}.md"
            fragment.parent.mkdir(parents=True, exist_ok=True)
            fragment.write_text(render(inc, chapter, inc.read_text(encoding="utf-8"), 2),
                                encoding="utf-8")
            chunks.append("{{#include " + fragment.relative_to(target.parent).as_posix() + "}}")
            chunks.append(render(entry.path, chapter, after))

        body = adapter.transform_chapter("\n\n".join(c.strip() for c in chunks if c.strip()) + "\n", entry)
        target.write_text(body, encoding="utf-8")
        heading = re.search(r"(?m)^# (.+?)(?: \{#[^}]+\})?$", body)
        name = entry.title or (heading[1] if heading else entry.docname)
        summary.append(f"- [{label(name)}]({chapter})")

    (src / "SUMMARY.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    settings = {
        "title": book_title,
        "authors": config.authors,
        "language": language or config.language,
        "src": "src",
    }
    lines = ["[book]", *(f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in settings.items()),
             "", "[output.html]", "mathjax-support = true", ""]
    (output_dir / "book.toml").write_text("\n".join(lines), encoding="utf-8")
