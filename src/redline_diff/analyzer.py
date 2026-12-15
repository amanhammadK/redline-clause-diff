"""Domain-aware extraction of defined terms, monetary figures, dates, sections, and risk terms."""

from __future__ import annotations

import re
from collections import Counter

from redline_diff.models import (
    DocumentSummary,
    ParagraphDiff,
    RiskTermHit,
    SectionMetric,
    TermDelta,
)
from redline_diff.tokenizer import detect_heading, split_paragraphs

# Defined term patterns commonly used in legal agreements, policies, and specifications.
_PAREN_DEFINED_TERM_RE = re.compile(
    r"\(\s*(?:(?:each|collectively|together|hereinafter|referred\s+to\s+as|"
    r"the|a|an|individually)\s*,?\s*)*"
    r'(?:["“])([A-Z][A-Za-z0-9\s/\-&]{1,50}?)(?:["”])\s*\)'
)
_MEANS_DEFINED_TERM_RE = re.compile(
    r'(?:["“])([A-Z][A-Za-z0-9\s/\-&]{1,50}?)(?:["”])\s+'
    r"(?:means|shall\s+mean|refers\s+to|is\s+defined\s+as|has\s+the\s+meaning)\b"
)
_AS_DEFINED_TERM_RE = re.compile(
    r"(?:defined\s+as|referred\s+to\s+as|known\s+as)\s+"
    r'(?:the\s+)?(?:["“])([A-Z][A-Za-z0-9\s/\-&]{1,50}?)(?:["”])',
    re.IGNORECASE,
)

# Monetary figure patterns (symbols and ISO currency codes).
_MONETARY_RE = re.compile(
    r"(?:"
    r"[$€£¥]\s?\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?(?:\s*(?:thousand|million|billion|trillion|[KMBkmb])\b)?"
    r"|\b(?:USD|EUR|GBP|CAD|AUD|CHF|JPY|SGD|AED|SAR)\s+\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?"
    r"(?:\s*(?:thousand|million|billion|trillion|[KMBkmb])\b)?"
    r"|\b\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?\s+(?:USD|EUR|GBP|CAD|AUD|CHF|JPY|SGD|AED|SAR)\b"
    r")"
)

# Calendar date patterns: ISO (YYYY-MM-DD), US/EU month-name forms, and numeric slash dates.
_MONTH_NAMES = (
    r"(?:Jan(?:uary|\.)?|Feb(?:ruary|\.)?|Mar(?:ch|\.)?|Apr(?:il|\.)?|May|"
    r"Jun(?:e|\.)?|Jul(?:y|\.)?|Aug(?:ust|\.)?|Sep(?:t(?:ember|\.)?|\.)?|"
    r"Oct(?:ober|\.)?|Nov(?:ember|\.)?|Dec(?:ember|\.)?)"
)
_DATE_RE = re.compile(
    rf"(?:"
    rf"\b\d{{4}}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])\b"
    rf"|\b{_MONTH_NAMES}\s+\d{{1,2}}(?:st|nd|rd|th)?,\s+\d{{4}}\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?{_MONTH_NAMES},?\s+\d{{4}}\b"
    rf"|\b(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01])/(?:19|20)\d{{2}}\b"
    rf")"
)

# Risk-bearing legal, policy, and RFC 2119 normative terms.
# Tuple structure: (category, canonical_label, pattern, case_sensitive)
_RISK_TERM_SPECS: tuple[tuple[str, str, str, bool], ...] = (
    ("liability", "indemnification", r"\bindemnif(?:y|ies|ied|ying|ication)\b", False),
    ("liability", "limitation of liability", r"\blimitation\s+of\s+liability\b", False),
    ("liability", "consequential damages", r"\bconsequential\s+damages\b", False),
    ("liability", "liquidated damages", r"\bliquidated\s+damages\b", False),
    ("liability", "gross negligence", r"\bgross\s+negligence\b", False),
    ("liability", "willful misconduct", r"\bwillful\s+misconduct\b", False),
    ("liability", "warranty disclaimer", r"\bas[\s-]is\b|\bwithout\s+warranty\b", False),
    (
        "termination",
        "termination for convenience",
        r"\bterminat(?:e|ion)\s+for\s+convenience\b",
        False,
    ),
    ("termination", "termination for cause", r"\bterminat(?:e|ion)\s+for\s+cause\b", False),
    ("termination", "automatic renewal", r"\bauto(?:matic)?[\s-]renew(?:al|s|ed)?\b", False),
    ("termination", "cure period", r"\bcure\s+period\b", False),
    ("ip_privacy", "intellectual property", r"\bintellectual\s+property\b", False),
    ("ip_privacy", "confidential information", r"\bconfidential\s+information\b", False),
    ("ip_privacy", "data breach", r"\b(?:data|security)\s+breach\b", False),
    ("ip_privacy", "non-compete", r"\bnon[\s-]compet(?:e|ition)\b", False),
    ("ip_privacy", "non-solicitation", r"\bnon[\s-]solicitation\b", False),
    ("governance", "arbitration", r"\barbitration\b", False),
    ("governance", "governing law", r"\bgoverning\s+law\b", False),
    ("governance", "class action waiver", r"\bclass\s+action\b", False),
    ("governance", "force majeure", r"\bforce\s+majeure\b", False),
    ("governance", "assignment", r"\bassign(?:ment|able)?\b", False),
    ("normative", "MUST NOT", r"\bMUST\s+NOT\b", True),
    ("normative", "SHALL NOT", r"\bSHALL\s+NOT\b", True),
    ("normative", "MUST", r"\bMUST\b(?!\s+NOT\b)", True),
    ("normative", "SHALL", r"\bSHALL\b(?!\s+NOT\b)", True),
    ("normative", "SHOULD NOT", r"\bSHOULD\s+NOT\b", True),
    ("normative", "SHOULD", r"\bSHOULD\b(?!\s+NOT\b)", True),
    ("normative", "MAY", r"\bMAY\b", True),
)

_COMPILED_RISK_TERMS: tuple[tuple[str, str, re.Pattern[str]], ...] = tuple(
    (cat, label, re.compile(pat, 0 if cs else re.IGNORECASE))
    for cat, label, pat, cs in _RISK_TERM_SPECS
)


def _normalize_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def extract_defined_terms(text: str) -> list[str]:
    """Extract explicitly defined terms in order of first appearance."""
    seen: set[str] = set()
    ordered: list[str] = []

    for pattern in (_PAREN_DEFINED_TERM_RE, _MEANS_DEFINED_TERM_RE, _AS_DEFINED_TERM_RE):
        for match in pattern.finditer(text):
            term = _normalize_whitespace(match.group(1))
            # Filter out overly generic single words or all-lowercase false positives.
            if len(term) < 2 or not any(ch.isalpha() for ch in term):
                continue
            key = term.casefold()
            if key not in seen:
                seen.add(key)
                ordered.append(term)

    return ordered


def extract_monetary_figures(text: str) -> list[str]:
    """Extract distinct monetary figures in order of appearance."""
    seen: set[str] = set()
    ordered: list[str] = []

    for match in _MONETARY_RE.finditer(text):
        raw = _normalize_whitespace(match.group(0))
        # Normalize "$ 500" -> "$500" for consistent comparison.
        normalized = re.sub(r"^([$€£¥])\s+", r"\1", raw)
        key = normalized.casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(normalized)

    return ordered


def extract_dates(text: str) -> list[str]:
    """Extract distinct calendar dates in order of appearance."""
    seen: set[str] = set()
    ordered: list[str] = []

    for match in _DATE_RE.finditer(text):
        normalized = _normalize_whitespace(match.group(0))
        key = normalized.casefold()
        if key not in seen:
            seen.add(key)
            ordered.append(normalized)

    return ordered


def extract_headings(text: str) -> list[str]:
    """Extract detected section headings across a document."""
    headings: list[str] = []
    for paragraph in split_paragraphs(text):
        heading = detect_heading(paragraph)
        if heading is not None:
            headings.append(heading)
    return headings


def _compute_term_delta(old_items: list[str], new_items: list[str]) -> TermDelta:
    old_map = {item.casefold(): item for item in old_items}
    new_map = {item.casefold(): item for item in new_items}

    added = [item for key, item in new_map.items() if key not in old_map]
    removed = [item for key, item in old_map.items() if key not in new_map]
    unchanged = sum(1 for key in old_map if key in new_map)

    return TermDelta(added=added, removed=removed, unchanged_count=unchanged)


def _compute_section_metric(old_text: str, new_text: str) -> SectionMetric:
    old_headings = extract_headings(old_text)
    new_headings = extract_headings(new_text)

    old_counts = Counter(h.casefold() for h in old_headings)
    new_counts = Counter(h.casefold() for h in new_headings)

    added: list[str] = []
    seen_new: Counter[str] = Counter()
    for heading in new_headings:
        key = heading.casefold()
        seen_new[key] += 1
        if seen_new[key] > old_counts[key]:
            added.append(heading)

    removed: list[str] = []
    seen_old: Counter[str] = Counter()
    for heading in old_headings:
        key = heading.casefold()
        seen_old[key] += 1
        if seen_old[key] > new_counts[key]:
            removed.append(heading)

    return SectionMetric(
        old_count=len(old_headings),
        new_count=len(new_headings),
        delta=len(new_headings) - len(old_headings),
        added_headings=added,
        removed_headings=removed,
    )


def compute_risk_terms(old_text: str, new_text: str) -> list[RiskTermHit]:
    """Count occurrences of legal, policy, and normative risk terms across versions."""
    hits: list[RiskTermHit] = []
    for category, label, pattern in _COMPILED_RISK_TERMS:
        old_count = len(pattern.findall(old_text))
        new_count = len(pattern.findall(new_text))
        if old_count > 0 or new_count > 0:
            hits.append(
                RiskTermHit(
                    category=category,
                    term=label,
                    old_count=old_count,
                    new_count=new_count,
                    delta=new_count - old_count,
                )
            )
    # Show changed risk terms first (largest absolute delta first), then unchanged ones.
    hits.sort(key=lambda item: (item.delta == 0, -abs(item.delta), item.category, item.term))
    return hits


def analyze_documents(
    old_text: str,
    new_text: str,
    paragraphs: list[ParagraphDiff],
    similarity_ratio: float,
) -> DocumentSummary:
    """Build a structured summary combining diff counts and domain entity deltas."""
    unchanged = sum(1 for p in paragraphs if p.status == "unchanged")
    modified = sum(1 for p in paragraphs if p.status == "modified")
    added = sum(1 for p in paragraphs if p.status == "added")
    removed = sum(1 for p in paragraphs if p.status == "removed")

    words_added = sum(p.words_added for p in paragraphs)
    words_removed = sum(p.words_removed for p in paragraphs)

    return DocumentSummary(
        paragraphs_total=len(paragraphs),
        paragraphs_unchanged=unchanged,
        paragraphs_modified=modified,
        paragraphs_added=added,
        paragraphs_removed=removed,
        words_added=words_added,
        words_removed=words_removed,
        net_word_delta=words_added - words_removed,
        similarity_ratio=round(similarity_ratio, 4),
        sections=_compute_section_metric(old_text, new_text),
        defined_terms=_compute_term_delta(
            extract_defined_terms(old_text), extract_defined_terms(new_text)
        ),
        monetary_figures=_compute_term_delta(
            extract_monetary_figures(old_text), extract_monetary_figures(new_text)
        ),
        dates=_compute_term_delta(extract_dates(old_text), extract_dates(new_text)),
        risk_terms=compute_risk_terms(old_text, new_text),
    )
