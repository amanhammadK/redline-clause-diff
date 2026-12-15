"""Word- and sentence-level redline diff generator with risk-term summaries."""

from __future__ import annotations

__version__ = "0.1.0"

from redline_diff.analyzer import (
    analyze_documents,
    compute_risk_terms,
    extract_dates,
    extract_defined_terms,
    extract_headings,
    extract_monetary_figures,
)
from redline_diff.engine import compare_files, compare_texts, diff_tokens
from redline_diff.models import (
    DocumentSummary,
    ParagraphDiff,
    RedlineReport,
    RiskTermHit,
    SectionMetric,
    TermDelta,
    TokenDiff,
)
from redline_diff.renderers import (
    render_ansi,
    render_ansi_summary,
    render_html,
    render_json,
    render_markdown,
    render_markdown_summary,
)

__all__ = [
    "__version__",
    "DocumentSummary",
    "ParagraphDiff",
    "RedlineReport",
    "RiskTermHit",
    "SectionMetric",
    "TermDelta",
    "TokenDiff",
    "analyze_documents",
    "compare_files",
    "compare_texts",
    "compute_risk_terms",
    "diff_tokens",
    "extract_dates",
    "extract_defined_terms",
    "extract_headings",
    "extract_monetary_figures",
    "render_ansi",
    "render_ansi_summary",
    "render_html",
    "render_json",
    "render_markdown",
    "render_markdown_summary",
]
