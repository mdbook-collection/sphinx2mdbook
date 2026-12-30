"""CLI for sphinx2mdbook."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sphinx2mdbook.converter import convert_sphinx


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sphinx2mdbook",
        description="Convert Sphinx reStructuredText projects to mdBook format.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_convert = sub.add_parser("convert", help="Convert a Sphinx source directory to an mdBook.")
    p_convert.add_argument("source_dir", type=Path, help="Path to Sphinx source directory (containing conf.py and index.rst)")
    p_convert.add_argument("-o", "--output", type=Path, required=True, help="Output directory for the mdBook")
    p_convert.add_argument("--depth", type=int, default=2, help="Split at chapters (1), sections (2) or deeper headings")
    p_convert.add_argument("--language", help="Override book language")
    p_convert.add_argument("--title", help="Override book title")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "convert":
            convert_sphinx(args.source_dir, args.output, language=args.language, title=args.title, depth=args.depth)
            print(f"[sphinx2mdbook] Exported mdBook to {args.output.resolve()}")
        return 0
    except Exception as exc:
        print(f"[sphinx2mdbook] Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
