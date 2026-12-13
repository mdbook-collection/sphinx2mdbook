# sphinx2quarto

Convert **Sphinx** (`conf.py` + `index.rst` + `.. toctree::` + `*.rst` / `*.inc`) projects into standard **Quarto Book** (`_quarto.yml` + `.qmd` chapters with `{{< include >}}` sections).

## Features

- **AST-based `conf.py` Parsing**: Safely extracts `project`, `author`, `copyright`, `highlight_language`, and `source_suffix` without executing arbitrary code.
- **Pandoc-powered RST Conversion**: Uses Quarto's bundled Pandoc to convert reStructuredText into clean Markdown, while stripping `::: index` blocks, resolving `:ref:` / `:numref:` cross-references, and normalizing math & callouts.
- **Chapter + Per-Section `{{< include >}}` Granularity**: Preserves clean `1..N` chapter numbering in `_quarto.yml` while storing `.. include::` subsections as `_<section>.qmd` files.
- **Decoupled Adapter Layer**: Clean `SphinxAdapter` interface for optional book-specific post-processing.

## Usage

```bash
PYTHONPATH=sphinx2quarto/python python3 -m sphinx2quarto.cli convert <sphinx-source-dir> -o <output-dir>
```

## License

This project is licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). See [LICENSE](LICENSE) for the full license text.
