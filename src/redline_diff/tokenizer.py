"""Deterministic paragraph, heading, word, and sentence tokenizers."""

from __future__ import annotations

import re

# Abbreviations whose trailing period should not terminate a sentence.
_ABBREVIATIONS: frozenset[str] = frozenset(
    {
        "art",
        "approx",
        "aug",
        "cf",
        "ch",
        "co",
        "corp",
        "dec",
        "dept",
        "dr",
        "e.g",
        "ed",
        "et al",
        "etc",
        "feb",
        "fig",
        "gov",
        "i.e",
        "inc",
        "jan",
        "jr",
        "ll.c",
        "llc",
        "ltd",
        "mar",
        "mr",
        "mrs",
        "ms",
        "no",
        "nos",
        "nov",
        "oct",
        "p",
        "pp",
        "para",
        "prof",
        "ref",
        "sec",
        "sect",
        "sep",
        "sept",
        "sr",
        "st",
        "u.s",
        "u.s.c",
        "v",
        "vs",
    }
)

# Word-level tokenizer that preserves whitespace and keeps dates/currency/numbers intact.
_WORD_TOKEN_RE = re.compile(
    r"\s+"
    r"|\b\d{4}-\d{2}-\d{2}\b"
    r"|[$€£¥]\d+(?:,\d{3})*(?:\.\d+)?[kKmMbB]?"
    r"|\d+(?:,\d{3})*(?:\.\d+)?%?"
    r"|[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*"
    r"|[^\w\s]"
)

# Detect word-like tokens for word counting (excluding pure whitespace and lone punctuation).
_COUNTABLE_WORD_RE = re.compile(r"[A-Za-z0-9]")

# Section heading patterns across Markdown, legal agreements, policies, and RFCs.
_MARKDOWN_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*$")
_LEGAL_SECTION_RE = re.compile(
    r"^(?:(?:ARTICLE|SECTION|CLAUSE|PART|SCHEDULE|EXHIBIT|APPENDIX|ANNEX)\s+"
    r"(?:[IVXLCDM]+|\d+(?:\.\d+)*|[A-Z])(?:\s*[:.\-–—]\s*|\s+|$).*)$",
    re.IGNORECASE,
)
_NUMBERED_HEADING_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?|[A-Z]\.|[IVXLCDM]+\.)\s+([A-Z][^\n]{1,90})$"
)
_ALL_CAPS_HEADING_RE = re.compile(r"^[A-Z0-9][A-Z0-9\s&/,\-()]{2,80}$")

# Potential sentence boundary: sentence-ending punctuation followed by closing quotes/parens
# and whitespace before the next sentence start.
_SENTENCE_BOUNDARY_RE = re.compile(r'([.!?]+["\')\]]*)(\s+)')


def normalize_newlines(text: str) -> str:
    """Normalize CRLF and CR line endings to LF."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def split_paragraphs(text: str) -> list[str]:
    """Split a document into logical paragraph/clause blocks.

    Blank lines always start a new paragraph. Single-line headings immediately
    followed by body text (without an intervening blank line) are also separated
    so heading changes are tracked independently from body text edits.
    """
    normalized = normalize_newlines(text).strip()
    if not normalized:
        return []

    raw_blocks = re.split(r"\n\s*\n+", normalized)
    paragraphs: list[str] = []

    for block in raw_blocks:
        lines = [line.rstrip() for line in block.split("\n")]
        if len(lines) == 1:
            cleaned = lines[0].strip()
            if cleaned:
                paragraphs.append(cleaned)
            continue

        # Separate leading heading lines if the block starts with a clear heading
        # directly above body prose.
        current_lines: list[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if _is_standalone_heading_line(stripped):
                if current_lines:
                    paragraphs.append("\n".join(current_lines))
                    current_lines = []
                paragraphs.append(stripped)
            else:
                current_lines.append(line)
        if current_lines:
            paragraphs.append("\n".join(current_lines))

    return paragraphs


def _is_standalone_heading_line(line: str) -> bool:
    """Check whether a single line looks unmistakably like a standalone section header."""
    if _MARKDOWN_HEADING_RE.match(line):
        return True
    if len(line) <= 90 and not line.endswith("."):
        if _LEGAL_SECTION_RE.match(line):
            return True
        if _ALL_CAPS_HEADING_RE.match(line) and any(ch.isalpha() for ch in line):
            return True
    return False


def detect_heading(paragraph: str) -> str | None:
    """Return a clean heading title if the paragraph represents a section header."""
    first_line = paragraph.strip().splitlines()[0].strip() if paragraph.strip() else ""
    if not first_line:
        return None

    md_match = _MARKDOWN_HEADING_RE.match(first_line)
    if md_match:
        return md_match.group(2).strip()

    # Multi-line paragraphs are only headings if they begin with an explicit numbered/legal title
    # and the heading itself is short; otherwise body clauses starting with "1. The..." are clauses.
    is_single_line = "\n" not in paragraph.strip()

    if is_single_line and len(first_line) <= 110:
        if _LEGAL_SECTION_RE.match(first_line) and not first_line.endswith("."):
            return first_line
        if _ALL_CAPS_HEADING_RE.match(first_line) and any(ch.isalpha() for ch in first_line):
            return first_line
        num_match = _NUMBERED_HEADING_RE.match(first_line)
        if num_match:
            # Avoid misclassifying a full body sentence (ending with terminal punctuation
            # or containing many words) as a heading.
            title_part = num_match.group(1).strip()
            if not title_part.endswith((".", ";", ",")) and len(title_part.split()) <= 12:
                return first_line

    return None


def tokenize_words(text: str) -> list[str]:
    """Split text into word, number/currency, punctuation, and whitespace tokens."""
    if not text:
        return []
    return _WORD_TOKEN_RE.findall(text)


def tokenize_sentences(text: str) -> list[str]:
    """Split text into sentence tokens while preserving trailing whitespace.

    Joining the returned list reproduces ``text`` exactly.
    """
    if not text:
        return []

    sentences: list[str] = []
    start = 0

    for match in _SENTENCE_BOUNDARY_RE.finditer(text):
        punct = match.group(1)
        end_pos = match.end()

        if punct.startswith(".") and _ends_with_abbreviation(text[start : match.start() + 1]):
            continue

        # Do not split right after a section numbering prefix like "1. " or "4.2. "
        prefix = text[start : match.start() + 1].strip()
        if re.fullmatch(r"(?:\d+(?:\.\d+)*|[A-Za-z]|[IVXLCDM]+)\.", prefix):
            continue

        sentences.append(text[start:end_pos])
        start = end_pos

    if start < len(text):
        sentences.append(text[start:])

    return sentences


def _ends_with_abbreviation(segment: str) -> bool:
    """Return True if ``segment`` ends with a known abbreviation ending in a period."""
    trimmed = segment.rstrip()
    if not trimmed.endswith("."):
        return False

    lower = trimmed.lower()
    if lower.endswith("et al."):
        return True

    # Extract final dotted or alphabetic token before the trailing period.
    token_match = re.search(r"([A-Za-z](?:\.[A-Za-z])*|[A-Za-z]+)\.$", trimmed)
    if not token_match:
        return False

    candidate = token_match.group(1).lower()
    if candidate in _ABBREVIATIONS:
        return True
    # Single-letter initials like "A." or "U.S."
    return len(candidate) == 1 or "." in candidate


def count_words(text: str) -> int:
    """Count word-like tokens (alphanumeric words, numbers, currency values)."""
    return sum(1 for tok in tokenize_words(text) if _COUNTABLE_WORD_RE.search(tok))
