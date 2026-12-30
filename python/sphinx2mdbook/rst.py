"""Adapt Pandoc's RST syntax tree before writing CommonMark for mdBook."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path


def find_pandoc() -> str:
    if executable := shutil.which("pandoc"):
        return executable
    raise FileNotFoundError("Install Pandoc and put pandoc on PATH.")


def _literal_includes(text: str, root: Path, source: Path, language: str) -> str:
    def expand(match: re.Match[str]) -> str:
        name = match[1].strip()
        base = root if name.startswith("/") else source.parent
        path = (base / name.lstrip("/")).resolve()
        # Some documentation trees keep the examples next to the Sphinx source.
        if not path.is_relative_to(root.parent):
            raise ValueError(f"Invalid literalinclude: {name}")
        options = dict(re.findall(r"(?m)^\s+:([\w-]+):[ \t]*(.*)$", match[2]))
        code = path.read_text(encoding="utf-8")
        if start := options.get("start-after"):
            code = code[code.index(start) + len(start):].lstrip("\r\n")
        if end := options.get("end-before"):
            code = code[:code.index(end)]
        lang = options.get("language", language)
        return f".. code-block:: {lang}\n\n{textwrap.indent(code, '   ')}\n"

    return re.sub(r"(?m)^\.\. literalinclude:: (.+)\n((?:[ \t]+:.*\n?)*)", expand, text)


def _reference(raw: str, current: str, labels: dict[str, tuple[str, str]]) -> dict:
    alias = re.fullmatch(r"(.+?)\s*<([^>]+)>", raw)
    key = (alias[2] if alias else raw).strip()
    name = key.replace("_", " ").replace("-", " ")
    caption = alias[1].strip().replace("%s", name) if alias else name
    label = {"t": "Str", "c": caption}
    target = labels.get(key.lstrip("/")) or labels.get(os.path.normpath(Path(current).parent / key))
    if not target:
        return label
    chapter, anchor = target
    href = Path(os.path.relpath(chapter, Path(current).parent)).as_posix()
    if anchor:
        href += "#" + anchor
    return {"t": "Link", "c": [["", [], []], [label], [href, ""]]}


def _math(kind: str, formula: str) -> dict:
    # Escape CommonMark syntax so MathJax receives the original TeX.
    formula = re.sub(r"([\\*_\[\]<>])", r"\\\1", formula)
    left, right = (r"\\(", r"\\)") if kind == "InlineMath" else (r"\\[", r"\\]")
    return {"t": "RawInline", "c": ["markdown", left + formula + right]}


def rst_to_md(text: str, current: str, labels: dict[str, tuple[str, str]],
              pandoc: str, root: Path, source: Path, language: str, level: int, dest: Path) -> str:
    if not text.strip():
        return ""
    text = re.sub(r"(?m)^\.\. index::.*(?:\n[ \t]+.*)*\n?", "", text)
    text = _literal_includes(text, root, source, language)

    def transform(node):
        if isinstance(node, list):
            return [transform(child) for child in node]
        if not isinstance(node, dict) or "c" not in node:
            return node
        kind, args = node["t"], node["c"]
        if kind == "Code" and dict(args[0][2]).get("role") in {"ref", "numref", "doc"}:
            return _reference(args[1], current, labels)
        if kind == "Span" and "title-ref" in args[0][1]:
            value = "".join(i.get("c", " ") for i in args[1] if i["t"] in {"Str", "Space"})
            return {"t": "Code", "c": [["", [], []], value]}
        if kind == "Math":
            return _math(args[0]["t"], args[1])
        if kind == "Header":
            args[0] = min(6, args[0] + level - 1)
            if args[1][0]:
                args[2].append({"t": "RawInline", "c": ["markdown", " {#" + args[1][0] + "}"]})
        if kind == "Image":
            url = args[2][0]
            if "://" not in url:
                folder = root if url.startswith("/") else source.parent
                path = (folder / url.lstrip("/")).resolve()
                if not path.is_relative_to(root):
                    raise ValueError(f"Invalid image: {url}")
                if path.suffix == ".*":
                    for ext in (".svg", ".png", ".jpg", ".jpeg", ".webp"):
                        if path.with_suffix(ext).is_file():
                            path = path.with_suffix(ext)
                            break
                if not path.is_file():
                    raise FileNotFoundError(f"Missing image in {source}: {url}")
                target = dest / path.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
                args[2][0] = Path(os.path.relpath(path, root / Path(current).parent)).as_posix()
                args[0] = ["", [], []]
        node["c"] = transform(args)
        return node

    def run(data: str, fmt: str, output: str) -> str:
        return subprocess.run([pandoc, "--sandbox", "-f", fmt, "-t", output, "--wrap=none"],
                              input=data, text=True, stdout=subprocess.PIPE, check=True).stdout

    doc = json.loads(run(text, "rst", "json"))
    doc["blocks"] = transform(doc["blocks"])
    md = run(json.dumps(doc), "json", "commonmark+alerts+footnotes+pipe_tables+strikeout")
    # Pandoc emits two trailing spaces for hard breaks in definition lists.
    lines = md.splitlines(keepends=True)
    fence = None
    for i, line in enumerate(lines):
        if fence:
            if line.strip() == fence:
                fence = None
        elif start := re.match(r"^\s*(`{3,}|~{3,})", line):
            fence = start[1]
        elif line.endswith("  \n"):
            lines[i] = line.rstrip() + "\\\n"
    return "".join(lines)
