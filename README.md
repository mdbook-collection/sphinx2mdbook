# sphinx2mdbook

Convert a Sphinx reStructuredText source directory into an mdBook project.
Use Python 3.11+, a recent Pandoc on `PATH` (tested with 3.15) and mdBook.

```sh
PYTHONPATH=python python3 -m sphinx2mdbook.cli convert /path/to/source -o out
mdbook build out --dest-dir "$(mktemp -d)"
python3 -m unittest discover -s tests
```

The source directory must contain `conf.py` and an index with a toctree.
The converter reads literal metadata without executing the configuration.
Use `--title` and `--language` to override it.

Visible toctree entries become chapters and their captions group chapters in
`src/SUMMARY.md`. Top-level `.. include::` directives expand in place before
splitting. The default `--depth 2` writes chapter introductions to
`chapter/index.md` and sections to `chapter/section.md`. Chapters without
sections stay in `chapter.md`. Use `--depth 1` to keep chapters together or
`--depth 3` to split subsections. Change depth in a fresh output directory.

Pandoc parses RST, and the converter adapts references, math, images and code
for CommonMark. Local code excerpts support `start-after` and `end-before`.
Use trusted source trees. Literal includes may read sibling files, as in the
Mathematics in Lean repositories.

Licensed under [Apache 2.0](LICENSE).
