"""Turn rendered Sphinx documents into mdBook pages, then resolve links."""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlsplit

_HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)(?: \{#([^}]+)\})?$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_LINK = re.compile(r"(?P<ticks>`+)(?!`).*?(?<!`)(?P=ticks)(?!`)|(?<=\]\()(?P<url>[^\s)]+)")


@dataclass
class Page:
    document: str
    stem: str
    title: str
    level: int
    indent: int = 0
    lines: list[str] = field(default_factory=list)
    anchors: list[str] = field(default_factory=list)
    children: list[Page] = field(default_factory=list)

    @property
    def path(self) -> str:
        return self.stem + ("/index.md" if self.children else ".md")


def _lines(lines):
    fence = ""
    for line in lines:
        if fence:
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
            yield line, True
        elif start := _FENCE.match(line):
            fence = start[1]
            yield line, True
        else:
            yield line, False


def split(document: str, title: str, body: str, depth: int) -> list[Page]:
    """Split only real headings, keeping the remaining hierarchy relative to each page."""
    root = Page(document, document.removesuffix(".md"), title, 1)
    pages = [root]
    stack = [root]
    used = set()
    for line, code in _lines(body.splitlines()):
        if not code and (heading := _HEADING.fullmatch(line)):
            level = len(heading[1])
            while len(stack) > 1 and stack[-1].level >= level:
                stack.pop()
            if 1 < level <= depth:
                parent = stack[-1]
                slug = re.sub(r"[\W_]+", "-", (heading[3] or heading[2]).lower()).strip("-")
                base = f"{parent.stem}/{slug or 'section'}"
                stem = base
                n = 1
                while stem.casefold() in used or stem.rsplit("/", 1)[-1] in {"index", "readme", "summary"}:
                    n += 1
                    stem = f"{base}-{n}"
                used.add(stem.casefold())
                page = Page(document, stem, heading[2], level, parent.indent + 1)
                parent.children.append(page)
                pages.append(page)
                stack.append(page)
            if heading[3]:
                stack[-1].anchors.append(heading[3])
            line = line[stack[-1].level - 1:]
        stack[-1].lines.append(line)
    return pages


def label(title: str) -> str:
    return re.sub(r"(?<!\\)([\[\]])", r"\\\1", title.replace("\n", " "))


def write_pages(src: Path, pages: list[Page], parts: dict[str, str] | None = None) -> None:
    targets = {}
    for page in pages:
        targets.setdefault((page.document, ""), page.path)
        for anchor in page.anchors:
            targets[page.document, anchor] = page.path

    def rewrite(m: re.Match[str]) -> str:
        if not m["url"]:
            return m[0]
        url = urlsplit(m["url"])
        if url.scheme or url.netloc or url.path.startswith("/"):
            return m[0]
        old = page.document
        if url.path:
            old = posixpath.normpath(posixpath.join(posixpath.dirname(page.document), url.path))
        target = targets.get((old, unquote(url.fragment)), targets.get((old, ""), old))
        new = posixpath.relpath(target, posixpath.dirname(page.path))
        if not url.path and page.path == target:
            new = ""
        return url._replace(path=new).geturl()

    summary = ["# Summary", ""]
    seen = set()
    for page in pages:
        if page.path.casefold() in seen:
            raise ValueError(f"Duplicate output path: {page.path}")
        seen.add(page.path.casefold())
        link = f"[{label(page.title)}]({page.path})"
        if page is pages[0]:
            summary.extend([link, ""])
        else:
            if page.level == 1 and parts and page.document in parts:
                summary.extend(["# " + parts[page.document], ""])
            summary.append("  " * page.indent + "- " + link)
        lines = [line if code else _LINK.sub(rewrite, line) for line, code in _lines(page.lines)]
        if page.children and not any(line.strip() for line in lines[1:]):
            lines = [lines[0], ""]
            for child in page.children:
                lines.append(f"- [{label(child.title)}]({posixpath.relpath(child.path, page.stem)})")
        target = src / page.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(lines).strip("\n") + "\n", encoding="utf-8")
    (src / "SUMMARY.md").write_text("\n".join(summary).rstrip() + "\n", encoding="utf-8")
