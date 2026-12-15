"""Tests for the redline diff engine and domain-aware document analyzer."""

from __future__ import annotations

import pytest

from redline_diff.analyzer import (
    extract_dates,
    extract_defined_terms,
    extract_monetary_figures,
)
from redline_diff.engine import compare_texts, diff_tokens

OLD_CONTRACT = """# Master Services Agreement

Effective Date: January 15, 2025

## 1. Definitions

This agreement is entered into between Acme Corp. (the "Provider") and Beta LLC ("Customer").
"Confidential Information" means all non-public technical or business data.

## 2. Fees and Liability

Customer shall pay $50,000 USD annually. Provider's limitation of liability is capped at $100,000.
The system MUST log all authentication attempts.

## 3. Termination

Either party may terminate for cause upon 30 days written notice with a cure period.
"""

NEW_CONTRACT = """# Master Services Agreement

Effective Date: March 1, 2026

## 1. Definitions

This agreement is entered into between Acme Corp. (the "Provider") and Beta LLC ("Customer").
"Confidential Information" means all non-public technical, financial, or business data.
"Subprocessor" means any third-party service provider processing personal data.

## 2. Fees and Liability

Customer shall pay $75,000 USD annually. Provider's limitation of liability is capped at $250,000.
Provider agrees to provide full indemnification against third-party IP claims.
The system MUST log all authentication attempts and MUST NOT store plaintext credentials.

## 3. Termination

Either party may terminate for cause upon 15 days written notice with a cure period,
or exercise termination for convenience with 60 days notice.

## 4. Arbitration

All disputes shall be resolved by binding arbitration under Delaware governing law.
"""


def test_word_level_diff_trims_boundary_whitespace() -> None:
    chunks = diff_tokens("pay $50,000 annually", "pay $75,000 annually", granularity="word")
    assert [(c.op, c.text) for c in chunks] == [
        ("equal", "pay "),
        ("delete", "$50,000"),
        ("insert", "$75,000"),
        ("equal", " annually"),
    ]


def test_sentence_level_diff_granularity() -> None:
    old = "Payment is due in 30 days. Late fees accrue at 1% monthly."
    new = "Payment is due in 30 days. Late fees accrue at 2% monthly."
    chunks = diff_tokens(old, new, granularity="sentence")
    assert chunks[0].op == "equal"
    assert chunks[0].text == "Payment is due in 30 days. "
    assert any(c.op == "delete" and "1%" in c.text for c in chunks)
    assert any(c.op == "insert" and "2%" in c.text for c in chunks)


def test_compare_texts_extracts_entities_sections_and_risk_terms() -> None:
    report = compare_texts(OLD_CONTRACT, NEW_CONTRACT, old_label="v1.md", new_label="v2.md")
    summary = report.summary

    assert summary.has_changes is True
    assert summary.has_risk_changes is True
    assert 0.0 < summary.similarity_ratio < 1.0
    assert summary.words_added > 0
    assert summary.words_removed > 0

    # Sections: added "## 4. Arbitration"
    assert summary.sections.old_count == 4
    assert summary.sections.new_count == 5
    assert summary.sections.delta == 1
    assert summary.sections.added_headings == ["4. Arbitration"]
    assert summary.sections.removed_headings == []

    # Defined terms: added "Subprocessor"
    assert "Subprocessor" in summary.defined_terms.added
    assert summary.defined_terms.removed == []
    assert summary.defined_terms.unchanged_count >= 3

    # Monetary figures: $50,000 & $100,000 replaced by $75,000 & $250,000
    assert "$75,000" in summary.monetary_figures.added
    assert "$250,000" in summary.monetary_figures.added
    assert "$50,000" in summary.monetary_figures.removed
    assert "$100,000" in summary.monetary_figures.removed

    # Dates: January 15, 2025 -> March 1, 2026
    assert summary.dates.added == ["March 1, 2026"]
    assert summary.dates.removed == ["January 15, 2025"]

    # Risk terms: indemnification, arbitration, governing law, MUST NOT, termination for convenience
    risk_by_term = {hit.term: hit for hit in summary.risk_terms}
    assert risk_by_term["indemnification"].delta == 1
    assert risk_by_term["arbitration"].delta == 2  # heading + body
    assert risk_by_term["governing law"].delta == 1
    assert risk_by_term["MUST NOT"].delta == 1
    assert risk_by_term["termination for convenience"].delta == 1


def test_identical_and_empty_documents() -> None:
    identical = compare_texts(OLD_CONTRACT, OLD_CONTRACT)
    assert identical.summary.has_changes is False
    assert identical.summary.has_risk_changes is False
    assert identical.summary.similarity_ratio == 1.0
    assert identical.summary.words_added == 0
    assert identical.summary.words_removed == 0

    empty = compare_texts("", "")
    assert empty.paragraphs == []
    assert empty.summary.similarity_ratio == 1.0
    assert empty.summary.has_changes is False


def test_paragraph_alignment_separates_unrelated_replace_blocks() -> None:
    old_doc = "Clause about privacy and cookie consent.\n\nOld unrelated clause about shipping."
    new_doc = (
        "Clause about privacy and updated cookie consent.\n\n"
        "Completely new clause covering GPU cluster uptime SLA."
    )
    report = compare_texts(old_doc, new_doc, similarity_threshold=0.4)
    statuses = [p.status for p in report.paragraphs]
    assert statuses == ["modified", "removed", "added"]


def test_invalid_engine_arguments_raise_value_error() -> None:
    with pytest.raises(ValueError, match="Unsupported granularity"):
        compare_texts("a", "b", granularity="char")  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="similarity_threshold"):
        compare_texts("a", "b", similarity_threshold=1.5)


def test_entity_extractors_handle_diverse_formats() -> None:
    text = (
        'The entity (hereinafter "Licensor") grants rights defined as "Licensed IP". '
        "Fees are EUR 12,500.50, £4,000, $2.5 million, and 900 CAD. "
        "Deadlines: 2026-06-30, 15th day of October, 2026, and 12/31/2026."
    )
    assert extract_defined_terms(text) == ["Licensor", "Licensed IP"]
    assert extract_monetary_figures(text) == ["EUR 12,500.50", "£4,000", "$2.5 million", "900 CAD"]
    assert extract_dates(text) == ["2026-06-30", "15th day of October, 2026", "12/31/2026"]
