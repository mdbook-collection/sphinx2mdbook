"""CLI for sphinx2quarto."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sphinx2quarto.converter import convert_sphinx


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sphinx2quarto",
        description="Convert Sphinx reStructuredText projects to Quarto Book format.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_convert = sub.add_parser("convert", help="Convert a Sphinx source directory to a Quarto Book.")
    p_convert.add_argument("source_dir", type=Path, help="Path to Sphinx source directory (containing conf.py and index.rst)")
    p_convert.add_argument("-o", "--output", type=Path, required=True, help="Output directory for the Quarto Book")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "convert":
            convert_sphinx(args.source_dir, args.output)
            print(f"[sphinx2quarto] Exported Quarto book to {args.output.resolve()}")
        return 0
    except Exception as exc:
        print(f"[sphinx2quarto] Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
