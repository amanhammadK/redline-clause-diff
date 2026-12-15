"""Tests for paragraph, heading, word, and sentence tokenization."""

from __future__ import annotations

from redline_diff.tokenizer import (
    count_words,
    detect_heading,
    split_paragraphs,
    tokenize_sentences,
    tokenize_words,
)


def test_word_tokenization_roundtrip_and_currency_intact() -> None:
    sample = 'Section 4.2: Acme Corp. shall pay $1,250,000.00 (a 15% increase) to "Vendor".'
    tokens = tokenize_words(sample)
    assert "".join(tokens) == sample
    assert "$1,250,000.00" in tokens
    assert "15%" in tokens
    assert count_words(sample) == 12


def test_sentence_tokenization_preserves_abbreviations_and_roundtrips() -> None:
    sample = (
        "Acme Inc. agrees to pay e.g. $5,000 under Sec. 3 of the U.S. Code. "
        "Notice must be sent to Dr. Smith, et al. within 10 days! "
        "Does this terminate automatically?"
    )
    sentences = tokenize_sentences(sample)
    assert "".join(sentences) == sample
    assert len(sentences) == 3
    assert sentences[0].startswith("Acme Inc.")
    assert sentences[1].startswith("Notice must")
    assert sentences[2].startswith("Does this")


def test_split_paragraphs_normalizes_crlf_and_separates_headings() -> None:
    text = (
        "SECTION 1. DEFINITIONS\r\n"
        '"Services" means hosted API access.\r\n\r\n'
        "## Payment Terms\r\n"
        "Invoices are due net 30."
    )
    paragraphs = split_paragraphs(text)
    assert paragraphs == [
        "SECTION 1. DEFINITIONS",
        '"Services" means hosted API access.',
        "## Payment Terms",
        "Invoices are due net 30.",
    ]


def test_detect_heading_distinguishes_titles_from_body_sentences() -> None:
    assert detect_heading("# Master Services Agreement") == "Master Services Agreement"
    assert detect_heading("Section 4.2 Limitation of Liability") == (
        "Section 4.2 Limitation of Liability"
    )
    assert detect_heading("EXHIBIT A") == "EXHIBIT A"
    assert detect_heading("4. Payment Terms") == "4. Payment Terms"
    # Full numbered sentence ending with a period should not be classified as a heading.
    assert (
        detect_heading("1. The Provider shall deliver the Deliverables within thirty days.") is None
    )
    assert detect_heading("This agreement is entered into as of January 1, 2026.") is None
