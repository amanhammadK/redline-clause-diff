"""HTML, Markdown, ANSI terminal, and JSON renderers for redline reports."""

from __future__ import annotations

import html
import json
import re

from redline_diff.models import DocumentSummary, ParagraphDiff, RedlineReport, TermDelta, TokenDiff

# ANSI escape codes.
_RESET = "\x1b[0m"
_BOLD = "\x1b[1m"
_DIM = "\x1b[2m"
_DEL_ANSI = "\x1b[31;9m"
_INS_ANSI = "\x1b[32;1;4m"
_RED = "\x1b[31m"
_GREEN = "\x1b[32m"
_CYAN = "\x1b[36m"
_YELLOW = "\x1b[33m"


def _filtered_paragraphs(report: RedlineReport, only_changes: bool) -> list[ParagraphDiff]:
    if not only_changes:
        return report.paragraphs
    return [p for p in report.paragraphs if p.status != "unchanged"]


def _format_signed(value: int) -> str:
    if value > 0:
        return f"+{value}"
    return str(value)


def _wrap_markdown_span(text: str, marker: str) -> str:
    """Wrap text in a Markdown inline marker (~~ or **) without trapping outer spaces/newlines."""
    if not text:
        return ""

    # Split per-line so multiline blocks produce valid Markdown per line.
    lines = text.split("\n")
    rendered_lines: list[str] = []
    for line in lines:
        if not line or line.isspace():
            rendered_lines.append(line)
            continue
        lead_match = re.match(r"^(\s*)", line)
        trail_match = re.search(r"(\s*)$", line)
        lead = lead_match.group(1) if lead_match else ""
        trail = trail_match.group(1) if trail_match else ""
        core = line[len(lead) : len(line) - len(trail) if trail else len(line)]
        if not core:
            rendered_lines.append(line)
        else:
            rendered_lines.append(f"{lead}{marker}{core}{marker}{trail}")
    return "\n".join(rendered_lines)


def _render_chunks_markdown(chunks: list[TokenDiff]) -> str:
    parts: list[str] = []
    for chunk in chunks:
        if chunk.op == "equal":
            parts.append(chunk.text)
        elif chunk.op == "delete":
            parts.append(_wrap_markdown_span(chunk.text, "~~"))
        elif chunk.op == "insert":
            parts.append(_wrap_markdown_span(chunk.text, "**"))
    return "".join(parts)


def render_markdown_summary(summary: DocumentSummary) -> str:
    """Render the change and risk-term summary as GitHub-flavored Markdown."""
    lines: list[str] = [
        "## Change Summary",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Similarity | {summary.similarity_ratio * 100:.1f}% |",
        (
            f"| Paragraphs | {summary.paragraphs_total} total "
            f"({summary.paragraphs_modified} modified, "
            f"+{summary.paragraphs_added} added, "
            f"-{summary.paragraphs_removed} removed) |"
        ),
        (
            f"| Words | +{summary.words_added} / -{summary.words_removed} "
            f"(net {_format_signed(summary.net_word_delta)}) |"
        ),
        (
            f"| Sections | {summary.sections.old_count} -> {summary.sections.new_count} "
            f"({_format_signed(summary.sections.delta)}) |"
        ),
        "",
    ]

    def _append_term_block(title: str, delta: TermDelta) -> None:
        lines.append(f"### {title}")
        if not delta.has_changes:
            lines.append(f"- No changes ({delta.unchanged_count} unchanged)")
        else:
            if delta.added:
                lines.append("- Added: " + ", ".join(f"`{item}`" for item in delta.added))
            if delta.removed:
                lines.append("- Removed: " + ", ".join(f"`{item}`" for item in delta.removed))
        lines.append("")

    _append_term_block("Defined Terms", summary.defined_terms)
    _append_term_block("Monetary Figures", summary.monetary_figures)
    _append_term_block("Dates", summary.dates)

    if summary.sections.added_headings or summary.sections.removed_headings:
        lines.append("### Section Heading Changes")
        for heading in summary.sections.added_headings:
            lines.append(f"- Added section: `{heading}`")
        for heading in summary.sections.removed_headings:
            lines.append(f"- Removed section: `{heading}`")
        lines.append("")

    changed_risks = [hit for hit in summary.risk_terms if hit.delta != 0]
    lines.append("### Risk-Term Shifts")
    if not changed_risks:
        lines.append("- No net changes across tracked legal and normative risk terms.")
    else:
        lines.append("| Term | Category | Before | After | Delta |")
        lines.append("| --- | --- | ---: | ---: | ---: |")
        for hit in changed_risks:
            lines.append(
                f"| `{hit.term}` | {hit.category} | {hit.old_count} | "
                f"{hit.new_count} | {_format_signed(hit.delta)} |"
            )
    lines.append("")
    return "\n".join(lines)


def render_markdown(
    report: RedlineReport,
    *,
    include_summary: bool = True,
    only_changes: bool = False,
) -> str:
    """Render a redline comparison report as Markdown with ~~deleted~~ and **inserted** spans."""
    lines: list[str] = [
        f"# Redline Comparison: {report.old_label} -> {report.new_label}",
        "",
        f"Granularity: `{report.granularity}`",
        "",
    ]

    if include_summary:
        lines.append(render_markdown_summary(report.summary).rstrip())
        lines.append("")

    lines.append("## Redline Text")
    lines.append("")

    paragraphs = _filtered_paragraphs(report, only_changes)
    if not paragraphs:
        lines.append("_No textual differences detected._")
        lines.append("")
        return "\n".join(lines)

    for para in paragraphs:
        rendered = _render_chunks_markdown(para.chunks)
        if para.status == "added":
            lines.append(f"> **[ADDED]** {rendered}")
        elif para.status == "removed":
            lines.append(f"> ~~[REMOVED]~~ {rendered}")
        else:
            lines.append(rendered)
        lines.append("")

    return "\n".join(lines)


def _render_chunks_ansi(chunks: list[TokenDiff], color: bool) -> str:
    parts: list[str] = []
    for chunk in chunks:
        if chunk.op == "equal":
            parts.append(chunk.text)
        elif chunk.op == "delete":
            if color:
                parts.append(f"{_DEL_ANSI}{chunk.text}{_RESET}")
            else:
                parts.append(f"[-{chunk.text}-]")
        elif chunk.op == "insert":
            if color:
                parts.append(f"{_INS_ANSI}{chunk.text}{_RESET}")
            else:
                parts.append(f"{{+{chunk.text}+}}")
    return "".join(parts)


def render_ansi_summary(summary: DocumentSummary, *, color: bool = True) -> str:
    """Render the change and risk-term summary for terminal output."""
    bold = _BOLD if color else ""
    dim = _DIM if color else ""
    red = _RED if color else ""
    green = _GREEN if color else ""
    cyan = _CYAN if color else ""
    yellow = _YELLOW if color else ""
    reset = _RESET if color else ""

    lines: list[str] = [
        f"{bold}{cyan}SUMMARY{reset}",
        f"  Similarity : {summary.similarity_ratio * 100:.1f}%",
        (
            f"  Paragraphs : {summary.paragraphs_total} total "
            f"({yellow}{summary.paragraphs_modified} modified{reset}, "
            f"{green}+{summary.paragraphs_added} added{reset}, "
            f"{red}-{summary.paragraphs_removed} removed{reset})"
        ),
        (
            f"  Words      : {green}+{summary.words_added}{reset} / "
            f"{red}-{summary.words_removed}{reset} "
            f"(net {_format_signed(summary.net_word_delta)})"
        ),
        (
            f"  Sections   : {summary.sections.old_count} -> {summary.sections.new_count} "
            f"({_format_signed(summary.sections.delta)})"
        ),
    ]

    def _append_delta(label: str, delta: TermDelta) -> None:
        if not delta.has_changes:
            lines.append(f"  {label:<12}: {dim}none ({delta.unchanged_count} unchanged){reset}")
            return
        segments: list[str] = []
        if delta.added:
            segments.append(f"{green}+[{', '.join(delta.added)}]{reset}")
        if delta.removed:
            segments.append(f"{red}-[{', '.join(delta.removed)}]{reset}")
        lines.append(f"  {label:<12}: {'  '.join(segments)}")

    _append_delta("Defined", summary.defined_terms)
    _append_delta("Monetary", summary.monetary_figures)
    _append_delta("Dates", summary.dates)

    changed_risks = [hit for hit in summary.risk_terms if hit.delta != 0]
    if changed_risks:
        lines.append(f"  {bold}Risk terms{reset} :")
        for hit in changed_risks:
            tone = green if hit.delta > 0 else red
            lines.append(
                f"    - {hit.term} ({hit.category}): "
                f"{hit.old_count} -> {hit.new_count} ({tone}{_format_signed(hit.delta)}{reset})"
            )
    else:
        lines.append(f"  Risk terms  : {dim}no net changes{reset}")

    return "\n".join(lines)


def render_ansi(
    report: RedlineReport,
    *,
    include_summary: bool = True,
    only_changes: bool = False,
    color: bool = True,
) -> str:
    """Render a redline comparison for terminal display with optional ANSI styling."""
    bold = _BOLD if color else ""
    dim = _DIM if color else ""
    red = _RED if color else ""
    green = _GREEN if color else ""
    yellow = _YELLOW if color else ""
    reset = _RESET if color else ""

    rule = "-" * 72
    lines: list[str] = [
        f"{bold}REDLINE{reset} {report.old_label} -> {report.new_label} "
        f"{dim}[{report.granularity}]{reset}",
        f"{dim}{rule}{reset}",
    ]

    if include_summary:
        lines.append(render_ansi_summary(report.summary, color=color))
        lines.append(f"{dim}{rule}{reset}")

    paragraphs = _filtered_paragraphs(report, only_changes)
    if not paragraphs:
        lines.append(f"{dim}No textual differences detected.{reset}")
        return "\n".join(lines) + "\n"

    for para in paragraphs:
        if para.status == "added":
            prefix = f"{green}[+]{reset} "
        elif para.status == "removed":
            prefix = f"{red}[-]{reset} "
        elif para.status == "modified":
            prefix = f"{yellow}[~]{reset} "
        else:
            prefix = f"{dim}[ ]{reset} "

        body = _render_chunks_ansi(para.chunks, color=color)
        lines.append(f"{prefix}{body}")
        lines.append("")

    return "\n".join(lines)


def _render_chunks_html(chunks: list[TokenDiff]) -> str:
    parts: list[str] = []
    for chunk in chunks:
        escaped = html.escape(chunk.text).replace("\n", "<br>\n")
        if chunk.op == "equal":
            parts.append(escaped)
        elif chunk.op == "delete":
            parts.append(f"<del>{escaped}</del>")
        elif chunk.op == "insert":
            parts.append(f"<ins>{escaped}</ins>")
    return "".join(parts)


def _render_html_badges(delta: TermDelta) -> str:
    if not delta.has_changes:
        return f'<span class="muted">No changes ({delta.unchanged_count} unchanged)</span>'
    items: list[str] = []
    for item in delta.added:
        items.append(f'<span class="badge badge-add">+{html.escape(item)}</span>')
    for item in delta.removed:
        items.append(f'<span class="badge badge-del">-{html.escape(item)}</span>')
    return " ".join(items)


def _render_html_summary(summary: DocumentSummary) -> str:
    changed_risks = [hit for hit in summary.risk_terms if hit.delta != 0]
    if changed_risks:
        rows = "\n".join(
            "<tr>"
            f"<td><code>{html.escape(hit.term)}</code></td>"
            f"<td>{html.escape(hit.category)}</td>"
            f'<td class="num">{hit.old_count}</td>'
            f'<td class="num">{hit.new_count}</td>'
            f'<td class="num {"delta-pos" if hit.delta > 0 else "delta-neg"}">'
            f"{html.escape(_format_signed(hit.delta))}</td>"
            "</tr>"
            for hit in changed_risks
        )
        risk_block = (
            '<table class="risk-table">'
            "<thead><tr><th>Risk Term</th><th>Category</th>"
            '<th class="num">Before</th><th class="num">After</th>'
            '<th class="num">Delta</th></tr></thead>'
            f"<tbody>{rows}</tbody></table>"
        )
    else:
        risk_block = '<p class="muted">No net changes across tracked legal or normative terms.</p>'

    section_notes: list[str] = []
    for heading in summary.sections.added_headings:
        section_notes.append(f'<span class="badge badge-add">+{html.escape(heading)}</span>')
    for heading in summary.sections.removed_headings:
        section_notes.append(f'<span class="badge badge-del">-{html.escape(heading)}</span>')
    section_badges = (
        " ".join(section_notes)
        if section_notes
        else '<span class="muted">No heading changes</span>'
    )

    return f"""
    <section class="summary-panel" aria-label="Change Summary">
      <div class="kpi-grid">
        <div class="kpi">
          <div class="kpi-label">Similarity</div>
          <div class="kpi-value">{summary.similarity_ratio * 100:.1f}%</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Word Delta</div>
          <div class="kpi-value">
            <span class="delta-pos">+{summary.words_added}</span> /
            <span class="delta-neg">-{summary.words_removed}</span>
          </div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Paragraphs</div>
          <div class="kpi-value">
            {summary.paragraphs_modified} mod &middot;
            +{summary.paragraphs_added} &middot;
            -{summary.paragraphs_removed}
          </div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Sections</div>
          <div class="kpi-value">
            {summary.sections.old_count} &rarr; {summary.sections.new_count}
            ({html.escape(_format_signed(summary.sections.delta))})
          </div>
        </div>
      </div>

      <dl class="entity-list">
        <dt>Defined Terms</dt>
        <dd>{_render_html_badges(summary.defined_terms)}</dd>
        <dt>Monetary Figures</dt>
        <dd>{_render_html_badges(summary.monetary_figures)}</dd>
        <dt>Dates</dt>
        <dd>{_render_html_badges(summary.dates)}</dd>
        <dt>Section Headings</dt>
        <dd>{section_badges}</dd>
      </dl>

      <div class="risk-section">
        <h2>Risk-Term Summary</h2>
        {risk_block}
      </div>
    </section>
    """


_HTML_STYLES = """
:root {
  --paper: #f9f7f2;
  --sheet: #ffffff;
  --ink: #1b1a18;
  --muted: #625f58;
  --rule: #dcd6ca;
  --ins-bg: #e4f3e8;
  --ins-ink: #14532d;
  --ins-line: #1f7a44;
  --del-bg: #fbe7e7;
  --del-ink: #7f1d1d;
  --del-line: #b91c1c;
  --mod-bar: #a16207;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  padding: 2rem 1.25rem;
  background: var(--paper);
  color: var(--ink);
  font-family: Georgia, "Times New Roman", serif;
  line-height: 1.65;
}
.document {
  max-width: 880px;
  margin: 0 auto;
  background: var(--sheet);
  border: 1px solid var(--rule);
  padding: 2.5rem 2.75rem;
  box-shadow: 0 2px 10px rgba(27, 26, 24, 0.05);
}
header.doc-header {
  border-bottom: 2px solid var(--ink);
  padding-bottom: 1rem;
  margin-bottom: 1.75rem;
}
header.doc-header h1 {
  margin: 0 0 0.4rem 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  font-size: 1.45rem;
  letter-spacing: -0.01em;
}
.meta {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  font-size: 0.86rem;
  color: var(--muted);
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.25rem;
}
.summary-panel {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  background: #fbfaf7;
  border: 1px solid var(--rule);
  padding: 1.25rem 1.4rem;
  margin-bottom: 2rem;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 0.85rem;
  margin-bottom: 1.1rem;
}
.kpi {
  border-left: 3px solid var(--ink);
  padding-left: 0.7rem;
}
.kpi-label {
  font-size: 0.72rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
}
.kpi-value {
  font-size: 1.05rem;
  font-weight: 600;
  margin-top: 0.15rem;
}
.entity-list {
  display: grid;
  grid-template-columns: 145px 1fr;
  gap: 0.55rem 0.9rem;
  margin: 0.9rem 0 1.1rem 0;
  font-size: 0.88rem;
}
.entity-list dt {
  font-weight: 600;
  color: var(--ink);
}
.entity-list dd {
  margin: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.badge {
  display: inline-block;
  padding: 0.12rem 0.45rem;
  font-size: 0.8rem;
  border-radius: 2px;
  border: 1px solid transparent;
}
.badge-add {
  background: var(--ins-bg);
  color: var(--ins-ink);
  border-color: #b7dec3;
}
.badge-del {
  background: var(--del-bg);
  color: var(--del-ink);
  border-color: #f0bebe;
}
.risk-section h2 {
  font-size: 0.85rem;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--muted);
  margin: 0.75rem 0 0.5rem 0;
}
.risk-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.84rem;
}
.risk-table th, .risk-table td {
  padding: 0.38rem 0.5rem;
  border-bottom: 1px solid var(--rule);
  text-align: left;
}
.risk-table th.num, .risk-table td.num { text-align: right; }
.delta-pos { color: var(--ins-ink); font-weight: 600; }
.delta-neg { color: var(--del-ink); font-weight: 600; }
.muted { color: var(--muted); font-style: italic; }
.redline-body { margin-top: 1.25rem; }
.clause {
  position: relative;
  padding: 0.55rem 0.85rem;
  margin: 0 0 0.85rem 0;
  border-left: 3px solid transparent;
}
.clause.status-modified { border-left-color: var(--mod-bar); background: #fffdf7; }
.clause.status-added { border-left-color: var(--ins-line); background: #f6fcf7; }
.clause.status-removed { border-left-color: var(--del-line); background: #fef8f8; }
.clause.is-heading {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
  font-weight: 700;
  font-size: 1.05rem;
  margin-top: 1.35rem;
}
ins {
  background: var(--ins-bg);
  color: var(--ins-ink);
  text-decoration: underline;
  text-decoration-color: var(--ins-line);
  text-underline-offset: 2px;
  padding: 0 1px;
}
del {
  background: var(--del-bg);
  color: var(--del-ink);
  text-decoration: line-through;
  text-decoration-color: var(--del-line);
  padding: 0 1px;
}
@media print {
  body { background: #ffffff; padding: 0; }
  .document {
    max-width: none;
    border: none;
    box-shadow: none;
    padding: 0;
  }
  .summary-panel { break-inside: avoid; }
  .clause { break-inside: avoid; }
  ins, del { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""


def render_html(
    report: RedlineReport,
    *,
    include_summary: bool = True,
    only_changes: bool = False,
    title: str | None = None,
) -> str:
    """Render a standalone, print-ready archival HTML redline document."""
    doc_title = title or f"Redline: {report.old_label} -> {report.new_label}"
    summary_html = _render_html_summary(report.summary) if include_summary else ""

    paragraphs = _filtered_paragraphs(report, only_changes)
    if not paragraphs:
        body_html = '<p class="muted">No textual differences detected.</p>'
    else:
        clause_blocks: list[str] = []
        for para in paragraphs:
            classes = ["clause", f"status-{para.status}"]
            if para.heading is not None:
                classes.append("is-heading")
            inner = _render_chunks_html(para.chunks)
            clause_blocks.append(f'<div class="{" ".join(classes)}">{inner}</div>')
        body_html = "\n".join(clause_blocks)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(doc_title)}</title>
  <style>{_HTML_STYLES}</style>
</head>
<body>
  <main class="document">
    <header class="doc-header">
      <h1>{html.escape(doc_title)}</h1>
      <div class="meta">
        <span><strong>Original:</strong> {html.escape(report.old_label)}</span>
        <span><strong>Revised:</strong> {html.escape(report.new_label)}</span>
        <span><strong>Granularity:</strong> {html.escape(report.granularity)}</span>
      </div>
    </header>
    {summary_html}
    <section class="redline-body" aria-label="Redline Comparison">
      {body_html}
    </section>
  </main>
</body>
</html>
"""


def render_json(report: RedlineReport, *, indent: int = 2) -> str:
    """Serialize a full RedlineReport to formatted JSON."""
    return json.dumps(report.to_dict(), indent=indent, ensure_ascii=False) + "\n"
