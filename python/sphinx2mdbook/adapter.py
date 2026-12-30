"""Pluggable adapter interface for book-specific Sphinx -> mdBook transformations."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from sphinx2mdbook.config import SphinxConfig
from sphinx2mdbook.toctree import TocEntry


class SphinxAdapter(Protocol):
    name: str

    def matches(self, config: SphinxConfig, source_dir: Path) -> bool:
        ...

    def transform_chapter(self, md: str, entry: TocEntry) -> str:
        ...


class DefaultAdapter:
    name = "default"

    def matches(self, config: SphinxConfig, source_dir: Path) -> bool:
        return True

    def transform_chapter(self, md: str, entry: TocEntry) -> str:
        return md
