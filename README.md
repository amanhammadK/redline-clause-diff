# redline-clause-diff

Word- and sentence-level redline diff generator for policies, RFCs, technical specifications, and legal agreements. Exports standalone print-ready HTML redlines, Markdown strikethrough/bold diffs, ANSI terminal views, and structured JSON reports, alongside automated summaries of added or removed defined terms, monetary figures, dates, section counts, and risk-term shifts.

Pure Python 3.10+ using only the standard library (zero runtime dependencies).

## Architecture

```
  old_doc.md / stdin        new_doc.md / stdin
          \                        /
           v                      v
  +-----------------------------------------+
  | tokenizer.py                            |
  | - Paragraph & heading segmentation      |
  | - Word (currency-safe) & sentence split |
  +--------------------+--------------------+
                       |
                       v
  +-----------------------------------------+
  | engine.py                               |
  | - SequenceMatcher + DP clause alignment |
  | - Inline token diff & whitespace trim   |
  +--------------------+--------------------+
                       |
                       v
  +-----------------------------------------+
  | analyzer.py                             |
  | - Defined terms, monetary figures, dates|
  | - Section counts & risk-term deltas     |
  +--------------------+--------------------+
                       |
                       v
  +-----------------------------------------+
  | renderers.py                            |
  | HTML (<ins>/<del>) | Markdown | ANSI    |
  | JSON report        | Summary-only views |
  +-----------------------------------------+
```

## Installation

Install directly from GitHub:

```bash
pip install git+https://github.com/amanhammadK/redline-clause-diff.git
```

Or install locally in editable mode for development:

```bash
git clone https://github.com/amanhammadK/redline-clause-diff.git
cd redline-clause-diff
pip install -e .
```

## Quick Start

Compare two contract or policy versions in the terminal:

```bash
redline-diff diff agreement_v1.md agreement_v2.md
```

Generate a standalone, print-ready HTML redline with archival styling:

```bash
redline-diff diff agreement_v1.md agreement_v2.md --format html -o redline.html
```

Generate a GitHub-flavored Markdown diff (showing only modified clauses) with sentence-level granularity:

```bash
redline-diff diff rfc_draft1.txt rfc_draft2.txt --format markdown --granularity sentence --only-changes
```

Pipe a version from stdin and fail CI if risk-bearing clauses, monetary figures, dates, or defined terms change:

```bash
git show HEAD~1:SECURITY_POLICY.md | redline-diff summary - SECURITY_POLICY.md --format json --fail-on-risk
```

### Sample Terminal Output (`--no-color`)

```text
REDLINE v1.md -> v2.md [word]
------------------------------------------------------------------------
SUMMARY
  Similarity : 76.4%
  Paragraphs : 10 total (3 modified, +2 added, -0 removed)
  Words      : +45 / -7 (net +38)
  Sections   : 4 -> 5 (+1)
  Defined    : +[Subprocessor]
  Monetary   : +[$75,000, $250,000]  -[$50,000, $100,000]
  Dates      : +[March 1, 2026]  -[January 15, 2025]
  Risk terms :
    - arbitration (governance): 0 -> 2 (+2)
    - governing law (governance): 0 -> 1 (+1)
    - indemnification (liability): 0 -> 1 (+1)
    - MUST NOT (normative): 0 -> 1 (+1)
    - termination for convenience (termination): 0 -> 1 (+1)
------------------------------------------------------------------------
[~] Effective Date: [-January 15, 2025-]{+March 1, 2026+}

[~] Customer shall pay [-$50,000-]{+$75,000+} USD annually. Provider's limitation of liability is capped at [-$100,000-]{+$250,000+}.
```

## CLI Reference

### Subcommands

| Subcommand | Description |
| --- | --- |
| `redline-diff diff <old_file> <new_file>` | Generate a full redline comparison in ANSI, HTML, Markdown, or JSON format. |
| `redline-diff summary <old_file> <new_file>` | Output only the change metrics, entity deltas, section counts, and risk-term shifts. |

Pass `-` for either `old_file` or `new_file` (not both) to read from `stdin`.

### Flags for `diff`

| Flag | Default | Description |
| --- | --- | --- |
| `-f, --format {ansi,html,markdown,json}` | `ansi` | Output format. |
| `-g, --granularity {word,sentence}` | `word` | Inline diff granularity. |
| `-o, --output <path>` | stdout | Write rendered output to a file path (creates parent directories). |
| `--only-changes` | off | Omit unchanged paragraphs from the redline body. |
| `--no-summary` | off | Omit the structured change and risk-term summary block. |
| `--no-color` | off | Disable ANSI escape codes and use `[-del-]` / `{+ins+}` markers instead. |
| `--old-label <label>` | filename | Custom label for the original document. |
| `--new-label <label>` | filename | Custom label for the revised document. |
| `--title <title>` | auto | Custom HTML `<title>` and document header. |
| `--similarity-threshold <float>` | `0.35` | Minimum ratio (`0.0`-`1.0`) to pair modified paragraphs within a replace hunk. |
| `--fail-on-diff` | off | Return exit code `1` if any textual difference is detected. |

### Flags for `summary`

| Flag | Default | Description |
| --- | --- | --- |
| `-f, --format {text,markdown,json}` | `text` | Summary output format. |
| `-g, --granularity {word,sentence}` | `word` | Token granularity used for word-delta counts. |
| `-o, --output <path>` | stdout | Write summary to a file path. |
| `--no-color` | off | Disable ANSI styling in `text` output. |
| `--fail-on-risk` | off | Return exit code `1` if defined terms, monetary figures, dates, or risk terms changed. |

### Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Success (or no diff/risk trigger when `--fail-on-diff` / `--fail-on-risk` is set). |
| `1` | Differences detected with `--fail-on-diff`, or risk/entity changes detected with `--fail-on-risk`. |
| `2` | Invalid arguments, unreadable path, encoding error, or dual-stdin invocation. |

## Python API

```python
from redline_diff import compare_texts, render_html, render_markdown

report = compare_texts(
    old_text='Fee is $50,000 USD. Effective January 15, 2025.',
    new_text='Fee is $75,000 USD. Effective March 1, 2026.',
    old_label="v1.txt",
    new_label="v2.txt",
    granularity="word",
)

print(report.summary.monetary_figures)
# TermDelta(added=['$75,000'], removed=['$50,000'], unchanged_count=0)

html_doc = render_html(report)
markdown_doc = render_markdown(report, only_changes=True)
```

## Development and Testing

```bash
ruff format --check src tests
ruff check src tests
pytest -q
python -m redline_diff --help
```

## License

MIT License. See [LICENSE](LICENSE) for details.
