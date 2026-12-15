"""Core word- and sentence-level redline diff engine."""

from __future__ import annotations

from difflib import SequenceMatcher
from pathlib import Path

from redline_diff.analyzer import analyze_documents
from redline_diff.models import (
    DiffGranularity,
    ParagraphDiff,
    RedlineReport,
    TokenDiff,
)
from redline_diff.tokenizer import (
    count_words,
    detect_heading,
    normalize_newlines,
    split_paragraphs,
    tokenize_sentences,
    tokenize_words,
)


def _tokenize_for_granularity(text: str, granularity: DiffGranularity) -> list[str]:
    if granularity == "word":
        return tokenize_words(text)
    if granularity == "sentence":
        return tokenize_sentences(text)
    raise ValueError(f"Unsupported granularity: {granularity!r}. Expected 'word' or 'sentence'.")


def _coalesce_chunks(raw_chunks: list[TokenDiff]) -> list[TokenDiff]:
    """Merge consecutive chunks with identical operations and drop empty spans."""
    merged: list[TokenDiff] = []
    for chunk in raw_chunks:
        if not chunk.text:
            continue
        if merged and merged[-1].op == chunk.op:
            merged[-1] = TokenDiff(op=chunk.op, text=merged[-1].text + chunk.text)
        else:
            merged.append(chunk)
    return merged


def _trim_boundary_whitespace(deleted: str, inserted: str) -> list[TokenDiff]:
    """Keep shared leading/trailing whitespace outside delete/insert markers."""
    prefix_len = 0
    max_prefix = min(len(deleted), len(inserted))
    while (
        prefix_len < max_prefix
        and deleted[prefix_len] == inserted[prefix_len]
        and deleted[prefix_len].isspace()
    ):
        prefix_len += 1

    del_body = deleted[prefix_len:]
    ins_body = inserted[prefix_len:]

    suffix_len = 0
    max_suffix = min(len(del_body), len(ins_body))
    while (
        suffix_len < max_suffix
        and del_body[len(del_body) - 1 - suffix_len] == ins_body[len(ins_body) - 1 - suffix_len]
        and del_body[len(del_body) - 1 - suffix_len].isspace()
    ):
        suffix_len += 1

    out: list[TokenDiff] = []
    if prefix_len:
        out.append(TokenDiff(op="equal", text=deleted[:prefix_len]))

    del_core = del_body[: len(del_body) - suffix_len] if suffix_len else del_body
    ins_core = ins_body[: len(ins_body) - suffix_len] if suffix_len else ins_body

    if del_core:
        out.append(TokenDiff(op="delete", text=del_core))
    if ins_core:
        out.append(TokenDiff(op="insert", text=ins_core))

    if suffix_len:
        out.append(TokenDiff(op="equal", text=del_body[len(del_body) - suffix_len :]))

    return out


def diff_tokens(
    old_text: str,
    new_text: str,
    *,
    granularity: DiffGranularity = "word",
) -> list[TokenDiff]:
    """Compute crisp inline token diffs between two strings."""
    if old_text == new_text:
        return [TokenDiff(op="equal", text=old_text)] if old_text else []

    old_tokens = _tokenize_for_granularity(old_text, granularity)
    new_tokens = _tokenize_for_granularity(new_text, granularity)

    matcher = SequenceMatcher(None, old_tokens, new_tokens, autojunk=False)
    chunks: list[TokenDiff] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            chunks.append(TokenDiff(op="equal", text="".join(old_tokens[i1:i2])))
        elif tag == "delete":
            chunks.append(TokenDiff(op="delete", text="".join(old_tokens[i1:i2])))
        elif tag == "insert":
            chunks.append(TokenDiff(op="insert", text="".join(new_tokens[j1:j2])))
        elif tag == "replace":
            deleted = "".join(old_tokens[i1:i2])
            inserted = "".join(new_tokens[j1:j2])
            chunks.extend(_trim_boundary_whitespace(deleted, inserted))

    return _coalesce_chunks(chunks)


def _paragraph_similarity(a: str, b: str) -> float:
    """Estimate normalized similarity between two paragraphs for clause alignment."""
    a_words = [tok.casefold() for tok in tokenize_words(a) if not tok.isspace()]
    b_words = [tok.casefold() for tok in tokenize_words(b) if not tok.isspace()]
    if not a_words and not b_words:
        return 1.0
    if not a_words or not b_words:
        return 0.0
    return SequenceMatcher(None, a_words, b_words, autojunk=False).ratio()


def _align_replace_block(
    old_slice: list[str],
    new_slice: list[str],
    similarity_threshold: float,
) -> list[tuple[str | None, str | None]]:
    """Pair modified paragraphs in a replace hunk, keeping distinct adds/removes separate."""
    if len(old_slice) == 1 and len(new_slice) == 1:
        sim = _paragraph_similarity(old_slice[0], new_slice[0])
        old_h = detect_heading(old_slice[0]) is not None
        new_h = detect_heading(new_slice[0]) is not None
        if sim >= similarity_threshold or (old_h and new_h):
            return [(old_slice[0], new_slice[0])]
        return [(old_slice[0], None), (None, new_slice[0])]

    # Score candidate pairs preserving monotonic document order via DP.
    m, n = len(old_slice), len(new_slice)
    scores = [
        [_paragraph_similarity(old_slice[i], new_slice[j]) for j in range(n)] for i in range(m)
    ]

    # dp[i][j] = best total similarity aligning old_slice[i:] and new_slice[j:]
    dp = [[0.0] * (n + 1) for _ in range(m + 1)]
    choice: list[list[str]] = [[""] * (n + 1) for _ in range(m + 1)]

    for i in range(m - 1, -1, -1):
        choice[i][n] = "del"
    for j in range(n - 1, -1, -1):
        choice[m][j] = "ins"

    for i in range(m - 1, -1, -1):
        for j in range(n - 1, -1, -1):
            best_val = dp[i + 1][j]
            best_act = "del"
            if dp[i][j + 1] > best_val:
                best_val = dp[i][j + 1]
                best_act = "ins"

            pair_score = scores[i][j]
            if pair_score >= similarity_threshold:
                cand = pair_score + dp[i + 1][j + 1]
                if cand >= best_val:
                    best_val = cand
                    best_act = "pair"

            dp[i][j] = best_val
            choice[i][j] = best_act

    pairs: list[tuple[str | None, str | None]] = []
    i = j = 0
    while i < m or j < n:
        act = choice[i][j]
        if act == "pair":
            pairs.append((old_slice[i], new_slice[j]))
            i += 1
            j += 1
        elif act == "del":
            pairs.append((old_slice[i], None))
            i += 1
        else:
            pairs.append((None, new_slice[j]))
            j += 1

    return pairs


def compare_texts(
    old_text: str,
    new_text: str,
    *,
    old_label: str = "Original",
    new_label: str = "Revised",
    granularity: DiffGranularity = "word",
    similarity_threshold: float = 0.35,
) -> RedlineReport:
    """Compare two document versions and produce a structured redline report."""
    if granularity not in ("word", "sentence"):
        raise ValueError(
            f"Unsupported granularity: {granularity!r}. Expected 'word' or 'sentence'."
        )
    if not 0.0 <= similarity_threshold <= 1.0:
        raise ValueError("similarity_threshold must be between 0.0 and 1.0.")

    norm_old = normalize_newlines(old_text)
    norm_new = normalize_newlines(new_text)

    old_paragraphs = split_paragraphs(norm_old)
    new_paragraphs = split_paragraphs(norm_new)

    matcher = SequenceMatcher(None, old_paragraphs, new_paragraphs, autojunk=False)
    aligned_pairs: list[tuple[str | None, str | None]] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for old_p, new_p in zip(old_paragraphs[i1:i2], new_paragraphs[j1:j2], strict=True):
                aligned_pairs.append((old_p, new_p))
        elif tag == "delete":
            for old_p in old_paragraphs[i1:i2]:
                aligned_pairs.append((old_p, None))
        elif tag == "insert":
            for new_p in new_paragraphs[j1:j2]:
                aligned_pairs.append((None, new_p))
        elif tag == "replace":
            aligned_pairs.extend(
                _align_replace_block(
                    old_paragraphs[i1:i2], new_paragraphs[j1:j2], similarity_threshold
                )
            )

    paragraph_diffs: list[ParagraphDiff] = []
    for idx, (old_p, new_p) in enumerate(aligned_pairs, start=1):
        if old_p is not None and new_p is not None:
            if old_p == new_p:
                chunks = [TokenDiff(op="equal", text=old_p)]
                paragraph_diffs.append(
                    ParagraphDiff(
                        index=idx,
                        status="unchanged",
                        heading=detect_heading(new_p),
                        old_text=old_p,
                        new_text=new_p,
                        chunks=chunks,
                        words_added=0,
                        words_removed=0,
                    )
                )
            else:
                chunks = diff_tokens(old_p, new_p, granularity=granularity)
                added_w = sum(count_words(c.text) for c in chunks if c.op == "insert")
                removed_w = sum(count_words(c.text) for c in chunks if c.op == "delete")
                paragraph_diffs.append(
                    ParagraphDiff(
                        index=idx,
                        status="modified",
                        heading=detect_heading(new_p) or detect_heading(old_p),
                        old_text=old_p,
                        new_text=new_p,
                        chunks=chunks,
                        words_added=added_w,
                        words_removed=removed_w,
                    )
                )
        elif old_p is None and new_p is not None:
            paragraph_diffs.append(
                ParagraphDiff(
                    index=idx,
                    status="added",
                    heading=detect_heading(new_p),
                    old_text="",
                    new_text=new_p,
                    chunks=[TokenDiff(op="insert", text=new_p)],
                    words_added=count_words(new_p),
                    words_removed=0,
                )
            )
        elif old_p is not None and new_p is None:
            paragraph_diffs.append(
                ParagraphDiff(
                    index=idx,
                    status="removed",
                    heading=detect_heading(old_p),
                    old_text=old_p,
                    new_text="",
                    chunks=[TokenDiff(op="delete", text=old_p)],
                    words_added=0,
                    words_removed=count_words(old_p),
                )
            )

    # Compute overall word-level similarity ratio across the full document.
    old_words = [tok for tok in tokenize_words(norm_old) if not tok.isspace()]
    new_words = [tok for tok in tokenize_words(norm_new) if not tok.isspace()]
    if not old_words and not new_words:
        overall_similarity = 1.0
    else:
        overall_similarity = SequenceMatcher(None, old_words, new_words, autojunk=False).ratio()

    summary = analyze_documents(norm_old, norm_new, paragraph_diffs, overall_similarity)
    return RedlineReport(
        old_label=old_label,
        new_label=new_label,
        granularity=granularity,
        paragraphs=paragraph_diffs,
        summary=summary,
    )


def compare_files(
    old_path: str | Path,
    new_path: str | Path,
    *,
    old_label: str | None = None,
    new_label: str | None = None,
    granularity: DiffGranularity = "word",
    similarity_threshold: float = 0.35,
    encoding: str = "utf-8",
) -> RedlineReport:
    """Read two UTF-8 text files and compare them."""
    old_p = Path(old_path)
    new_p = Path(new_path)
    old_text = old_p.read_text(encoding=encoding)
    new_text = new_p.read_text(encoding=encoding)
    return compare_texts(
        old_text,
        new_text,
        old_label=old_label or old_p.name,
        new_label=new_label or new_p.name,
        granularity=granularity,
        similarity_threshold=similarity_threshold,
    )
