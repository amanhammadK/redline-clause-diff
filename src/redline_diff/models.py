"""Data models for redline diffs and document change summaries."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

DiffGranularity = Literal["word", "sentence"]
ChunkOp = Literal["equal", "insert", "delete"]
ParagraphStatus = Literal["unchanged", "modified", "added", "removed"]


@dataclass(frozen=True)
class TokenDiff:
    """A contiguous span of equal, inserted, or deleted text."""

    op: ChunkOp
    text: str


@dataclass(frozen=True)
class ParagraphDiff:
    """Comparison result for a single aligned clause or paragraph."""

    index: int
    status: ParagraphStatus
    heading: str | None
    old_text: str
    new_text: str
    chunks: list[TokenDiff] = field(default_factory=list)
    words_added: int = 0
    words_removed: int = 0


@dataclass(frozen=True)
class TermDelta:
    """Added and removed items for a tracked entity category."""

    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    unchanged_count: int = 0

    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.removed)


@dataclass(frozen=True)
class SectionMetric:
    """Section heading counts and heading-level deltas across document versions."""

    old_count: int
    new_count: int
    delta: int
    added_headings: list[str] = field(default_factory=list)
    removed_headings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RiskTermHit:
    """Occurrence delta for a legal, policy, or normative specification risk term."""

    category: str
    term: str
    old_count: int
    new_count: int
    delta: int


@dataclass(frozen=True)
class DocumentSummary:
    """Structured summary of textual and domain-level changes."""

    paragraphs_total: int
    paragraphs_unchanged: int
    paragraphs_modified: int
    paragraphs_added: int
    paragraphs_removed: int
    words_added: int
    words_removed: int
    net_word_delta: int
    similarity_ratio: float
    sections: SectionMetric
    defined_terms: TermDelta
    monetary_figures: TermDelta
    dates: TermDelta
    risk_terms: list[RiskTermHit] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return (
            self.paragraphs_modified > 0 or self.paragraphs_added > 0 or self.paragraphs_removed > 0
        )

    @property
    def has_risk_changes(self) -> bool:
        return (
            self.defined_terms.has_changes
            or self.monetary_figures.has_changes
            or self.dates.has_changes
            or any(hit.delta != 0 for hit in self.risk_terms)
        )


@dataclass(frozen=True)
class RedlineReport:
    """Complete redline comparison report between two document versions."""

    old_label: str
    new_label: str
    granularity: DiffGranularity
    paragraphs: list[ParagraphDiff]
    summary: DocumentSummary

    def to_dict(self) -> dict[str, Any]:
        """Serialize the report to a plain JSON-compatible dictionary."""
        return asdict(self)
