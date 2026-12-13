"""Convert Sphinx reStructuredText fragments to Quarto Markdown using Pandoc."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

_INDEX_DIV_RE = re.compile(r"(?m)^::: index\n.*?\n:::\n*")
_INCLUDE_LINE_RE = re.compile(r"(?m)^\.\.\s+include::\s+.+$\n?")
_LABEL_LINE_RE = re.compile(r"(?m)^\.\.\s+_([A-Za-z0-9_.:-]+):\s*$")
_SPHINX_REF_RE = re.compile(r":(?:numref|ref|doc):`([^`]+)`")
_PANDOC_REF_SPAN_RE = re.compile(r"\[([^\]]+)\]\{\.title-ref\}|:(?:numref|ref|doc):`([^`]+)`")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def find_pandoc() -> str:
    """Locate Pandoc (system PATH or Quarto's bundled Pandoc)."""
    sys_pandoc = shutil.which("pandoc")
    if sys_pandoc:
        return sys_pandoc
    candidates = [
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "x86_64" / "pandoc",
        Path.home() / ".local" / "opt" / "quarto" / "bin" / "tools" / "pandoc",
        Path("/opt/quarto/bin/tools/x86_64/pandoc"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    raise FileNotFoundError("pandoc executable not found in PATH or Quarto installation.")


def _preprocess_rst(
    rst_text: str,
    strip_includes: bool = True,
) -> str:
    """Clean Sphinx-specific directives before handing RST to Pandoc."""
    text = rst_text
    if strip_includes:
        text = _INCLUDE_LINE_RE.sub("", text)
    return text


def _resolve_sphinx_refs(
    md_text: str,
    current_qmd: str,
    labels: dict[str, tuple[str, str]],
) -> str:
    """Resolve Sphinx `:ref:` / `:numref:` / `:doc:` roles into relative `.qmd` links."""
    current_dir = Path(current_qmd).parent

    def _replace(m: re.Match[str]) -> str:
        raw = m.group(1) or m.group(2) or ""
        m_alias = re.match(r"^(.+?)\s*<([^>]+)>$", raw)
        if m_alias:
            label_text = m_alias.group(1).strip()
            target_key = m_alias.group(2).strip()
        else:
            target_key = raw.strip()
            label_text = target_key.replace("_", " ").replace("-", " ")

        if target_key in labels:
            target_qmd, anchor = labels[target_key]
            rel = Path(os.path.relpath(target_qmd, start=current_dir)).as_posix()
            return f"[{label_text}]({rel}#{anchor})"
        return f"`{label_text}`"

    # Pandoc converts `:ref:\`foo\`` to `` `foo`{.interpreted-text role="ref"} ``
    interpreted_re = re.compile(r"(?:`([^`]+)`|\[([^\]]+)\])\{\.interpreted-text\s+role=\"(?:numref|ref|doc)\"\}")

    def _replace_interpreted(m: re.Match[str]) -> str:
        raw = m.group(1) or m.group(2) or ""
        m_alias = re.match(r"^(.+?)\s*<([^>]+)>$", raw)
        if m_alias:
            label_text = m_alias.group(1).strip()
            target_key = m_alias.group(2).strip()
        else:
            target_key = raw.strip()
            label_text = target_key.replace("_", " ").replace("-", " ")
        if target_key in labels:
            target_qmd, anchor = labels[target_key]
            rel = Path(os.path.relpath(target_qmd, start=current_dir)).as_posix()
            return f"[{label_text}]({rel}#{anchor})"
        return label_text

    out = interpreted_re.sub(_replace_interpreted, md_text)
    out = _SPHINX_REF_RE.sub(_replace, out)
    return out


def _attach_rst_label_to_first_heading(rst_text: str, md_text: str) -> str:
    """If RST begins with `.. _label:`, attach `{#label}` to the first heading in `md_text`."""
    m_lbl = _LABEL_LINE_RE.search(rst_text[:300])
    if not m_lbl:
        return md_text
    lbl = m_lbl.group(1)
    lines = md_text.splitlines()
    in_fence = False
    for idx, line in enumerate(lines):
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m_h = _HEADING_RE.match(line)
        if m_h:
            if f"#{lbl}" not in line:
                if line.rstrip().endswith("}"):
                    lines[idx] = line.rstrip()[:-1] + f" #{lbl}}}"
                else:
                    lines[idx] = f"{line} {{#{lbl}}}"
            break
    return "\n".join(lines) + ("\n" if md_text.endswith("\n") else "")


def shift_headings(md_text: str, min_level: int) -> str:
    """Shift Markdown headings outside code fences so the first heading is at least `min_level`."""
    lines = md_text.splitlines()
    first_level: int | None = None
    in_fence = False
    for line in lines:
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m:
                first_level = len(m.group(1))
                break
    if first_level is None or first_level >= min_level:
        return md_text

    delta = min_level - first_level
    out: list[str] = []
    in_fence = False
    for line in lines:
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            out.append(line)
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m:
                new_lvl = min(6, len(m.group(1)) + delta)
                out.append(f"{'#' * new_lvl} {m.group(2)}")
                continue
        out.append(line)
    return "\n".join(out) + ("\n" if md_text.endswith("\n") else "")


def rst_to_qmd(
    rst_text: str,
    current_qmd: str,
    labels: dict[str, tuple[str, str]],
    pandoc_bin: str | None = None,
    strip_includes: bool = True,
) -> str:
    """Convert RST text to Quarto Markdown via Pandoc + Sphinx post-processing."""
    pandoc = pandoc_bin or find_pandoc()
    pre = _preprocess_rst(rst_text, strip_includes=strip_includes)
    if not pre.strip():
        return ""

    proc = subprocess.run(
        [pandoc, "-f", "rst", "-t", "markdown+tex_math_dollars", "--wrap=none"],
        input=pre,
        text=True,
        capture_output=True,
        check=True,
    )
    md = proc.stdout
    md = _INDEX_DIV_RE.sub("", md)
    md = _resolve_sphinx_refs(md, current_qmd, labels)
    md = _attach_rst_label_to_first_heading(rst_text, md)
    # Normalize ` ``` lean ` -> ` ```lean `
    md = re.sub(r"(?m)^```\s+([A-Za-z0-9_-]+)\s*$", r"```\1", md)
    # Collapse excessive blank lines
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip() + "\n"
