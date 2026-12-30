"""Parse Sphinx `index.rst` toctree and chapter `.. include::` directives."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

_TOCTREE_RE = re.compile(r"^\.\.\s+toctree::\s*$")
_INCLUDE_RE = re.compile(r"^\.\.\s+include::\s+(.+?)\s*$")
_LABEL_RE = re.compile(r"^\.\.\s+_([A-Za-z0-9_.:-]+):\s*$")
_OPTION_RE = re.compile(r"^\s+:([A-Za-z0-9_-]+):(.*)$")


@dataclass
class TocEntry:
    docname: str
    path: Path
    title: str | None = None
    includes: list[Path] = field(default_factory=list)
    part: str | None = None


def parse_toctree_entries(index_rst: Path, suffix: str = ".rst") -> list[TocEntry]:
    """Extract ordered document entries from `.. toctree::` blocks in `index.rst`."""
    lines = index_rst.read_text(encoding="utf-8").splitlines()
    entries: list[TocEntry] = []
    seen: set[str] = set()

    in_toctree = False
    is_hidden = False
    toctree_indent = 0
    caption = None

    for line in lines:
        stripped = line.strip()
        if not in_toctree:
            if _TOCTREE_RE.match(stripped):
                in_toctree = True
                is_hidden = False
                caption = None
                toctree_indent = len(line) - len(line.lstrip())
            continue

        if not stripped:
            continue

        cur_indent = len(line) - len(line.lstrip())
        if cur_indent <= toctree_indent:
            in_toctree = False
            if _TOCTREE_RE.match(stripped):
                in_toctree = True
                is_hidden = False
                caption = None
                toctree_indent = cur_indent
            continue

        m_opt = _OPTION_RE.match(line)
        if m_opt:
            if m_opt.group(1) == "caption":
                caption = m_opt[2].strip()
            if m_opt.group(1) == "hidden":
                is_hidden = True
            continue

        if is_hidden:
            continue

        # Handle `Title <docname>` or plain `docname`
        m_alias = re.match(r"^(.+?)<([^>]+)>$", stripped)
        title = m_alias[1].strip() if m_alias else None
        docname = (m_alias[2].strip() if m_alias else stripped).lstrip("/").removesuffix(suffix)
        if ".." in Path(docname).parts:
            raise ValueError(f"Invalid document path: {docname}")
        if docname in seen or docname.lower() == "genindex":
            continue

        doc_path = index_rst.parent / f"{docname}{suffix}"
        if not doc_path.exists():
            doc_path = index_rst.parent / docname
        if doc_path.is_file():
            seen.add(docname)
            includes = extract_includes(doc_path, index_rst.parent)
            entries.append(TocEntry(docname=docname, path=doc_path, title=title, includes=includes, part=caption))
            caption = None

    return entries


def extract_includes(rst_file: Path, source_dir: Path) -> list[Path]:
    """Return ordered `.. include::` paths inside `rst_file`."""
    includes: list[Path] = []
    for line in rst_file.read_text(encoding="utf-8").splitlines():
        m = _INCLUDE_RE.match(line)
        if m:
            name = m[1].strip()
            base = source_dir if name.startswith("/") else rst_file.parent
            inc_path = (base / name.lstrip("/")).resolve()
            if not inc_path.is_relative_to(source_dir.resolve()) or not inc_path.is_file():
                raise FileNotFoundError(f"Invalid include: {name}")
            includes.append(inc_path)
    return includes


def collect_labels(entries: list[TocEntry]) -> dict[str, tuple[str, str]]:
    """
    Collect Sphinx `.. _label:` definitions across all chapters and their included files.
    Returns `{label: (chapter_md_rel, anchor_id)}`.
    """
    labels: dict[str, tuple[str, str]] = {}
    for entry in entries:
        md_rel = f"{entry.docname}.md"
        labels[entry.docname] = (md_rel, "")
        files = [entry.path] + entry.includes
        for f in files:
            for line in f.read_text(encoding="utf-8").splitlines():
                m = _LABEL_RE.match(line.strip())
                if m:
                    lbl = m.group(1)
                    labels[lbl] = (md_rel, lbl)
    return labels
