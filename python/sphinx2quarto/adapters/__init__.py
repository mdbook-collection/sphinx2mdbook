"""Registry of Sphinx book adapters."""

from __future__ import annotations

from pathlib import Path

from sphinx2quarto.adapter import DefaultAdapter, SphinxAdapter
from sphinx2quarto.config import SphinxConfig

_BOOK_ADAPTERS: list[SphinxAdapter] = []
_DEFAULT_ADAPTER = DefaultAdapter()


def resolve_adapter(config: SphinxConfig, source_dir: Path) -> SphinxAdapter:
    for adapter in _BOOK_ADAPTERS:
        if adapter.matches(config, source_dir):
            return adapter
    return _DEFAULT_ADAPTER
