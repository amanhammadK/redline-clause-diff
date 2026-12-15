"""Command-line interface for redline-clause-diff."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from redline_diff import __version__
from redline_diff.engine import compare_texts
from redline_diff.renderers import (
    render_ansi,
    render_ansi_summary,
    render_html,
    render_json,
    render_markdown,
    render_markdown_summary,
)


def _read_source(source: str, stdin: TextIO) -> tuple[str, str]:
    if source == "-":
        return stdin.read(), "stdin"
    path = Path(source)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {source}")
    if path.is_dir():
        raise IsADirectoryError(f"Expected a file, got a directory: {source}")
    return path.read_text(encoding="utf-8"), path.name


def _write_output(content: str, output_path: str | None, stdout: TextIO) -> None:
    if output_path:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    else:
        stdout.write(content)


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="redline-diff",
        description=(
            "Word- and sentence-level redline diff generator for policies, RFCs, "
            "specifications, and legal documents."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # `diff` subcommand
    diff_parser = subparsers.add_parser(
        "diff",
        help="Generate a redline comparison between two documents.",
    )
    diff_parser.add_argument("old_file", help="Path to the original document (or '-' for stdin).")
    diff_parser.add_argument("new_file", help="Path to the revised document (or '-' for stdin).")
    diff_parser.add_argument(
        "-f",
        "--format",
        choices=("ansi", "html", "markdown", "json"),
        default="ansi",
        help="Output format (default: ansi).",
    )
    diff_parser.add_argument(
        "-g",
        "--granularity",
        choices=("word", "sentence"),
        default="word",
        help="Inline diff granularity (default: word).",
    )
    diff_parser.add_argument(
        "-o",
        "--output",
        help="Write rendered output to a file path instead of stdout.",
    )
    diff_parser.add_argument(
        "--only-changes",
        action="store_true",
        help="Omit unchanged paragraphs from the redline body.",
    )
    diff_parser.add_argument(
        "--no-summary",
        action="store_true",
        help="Omit the structured change and risk-term summary block.",
    )
    diff_parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI escape sequences (uses [-del-] / {+ins+} markers).",
    )
    diff_parser.add_argument(
        "--old-label",
        help="Custom display label for the original document.",
    )
    diff_parser.add_argument(
        "--new-label",
        help="Custom display label for the revised document.",
    )
    diff_parser.add_argument(
        "--title",
        help="Custom document title for HTML output.",
    )
    diff_parser.add_argument(
        "--similarity-threshold",
        type=float,
        default=0.35,
        help="Minimum similarity (0.0-1.0) to pair modified paragraphs (default: 0.35).",
    )
    diff_parser.add_argument(
        "--fail-on-diff",
        action="store_true",
        help="Exit with code 1 if any textual difference is detected.",
    )

    # `summary` subcommand
    summary_parser = subparsers.add_parser(
        "summary",
        help="Print only the structured change, entity, and risk-term summary.",
    )
    summary_parser.add_argument(
        "old_file", help="Path to the original document (or '-' for stdin)."
    )
    summary_parser.add_argument("new_file", help="Path to the revised document (or '-' for stdin).")
    summary_parser.add_argument(
        "-f",
        "--format",
        choices=("text", "markdown", "json"),
        default="text",
        help="Summary output format (default: text).",
    )
    summary_parser.add_argument(
        "-g",
        "--granularity",
        choices=("word", "sentence"),
        default="word",
        help="Inline diff granularity for word-delta counts (default: word).",
    )
    summary_parser.add_argument(
        "-o",
        "--output",
        help="Write summary output to a file path instead of stdout.",
    )
    summary_parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI colors in text summary output.",
    )
    summary_parser.add_argument(
        "--fail-on-risk",
        action="store_true",
        help="Exit with code 1 if defined terms, monetary figures, dates, or risk terms changed.",
    )

    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    stdin: TextIO | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    """Entry point for the ``redline-diff`` CLI."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout
    err_stream = stderr if stderr is not None else sys.stderr

    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    if args.old_file == "-" and args.new_file == "-":
        err_stream.write("Error: cannot read both old_file and new_file from stdin ('-').\n")
        return 2

    try:
        old_text, default_old_label = _read_source(args.old_file, in_stream)
        new_text, default_new_label = _read_source(args.new_file, in_stream)
    except (OSError, UnicodeDecodeError) as exc:
        err_stream.write(f"Error reading input: {exc}\n")
        return 2

    similarity_threshold = getattr(args, "similarity_threshold", 0.35)
    try:
        report = compare_texts(
            old_text,
            new_text,
            old_label=getattr(args, "old_label", None) or default_old_label,
            new_label=getattr(args, "new_label", None) or default_new_label,
            granularity=args.granularity,
            similarity_threshold=similarity_threshold,
        )
    except ValueError as exc:
        err_stream.write(f"Error: {exc}\n")
        return 2

    use_color = not args.no_color

    try:
        if args.command == "diff":
            include_summary = not args.no_summary
            if args.format == "html":
                rendered = render_html(
                    report,
                    include_summary=include_summary,
                    only_changes=args.only_changes,
                    title=args.title,
                )
            elif args.format == "markdown":
                rendered = render_markdown(
                    report,
                    include_summary=include_summary,
                    only_changes=args.only_changes,
                )
            elif args.format == "json":
                rendered = render_json(report)
            else:
                rendered = render_ansi(
                    report,
                    include_summary=include_summary,
                    only_changes=args.only_changes,
                    color=use_color,
                )
            _write_output(rendered, args.output, out_stream)
            if args.fail_on_diff and report.summary.has_changes:
                return 1
            return 0

        if args.command == "summary":
            if args.format == "json":
                rendered = json.dumps(asdict(report.summary), indent=2, ensure_ascii=False) + "\n"
            elif args.format == "markdown":
                rendered = render_markdown_summary(report.summary)
            else:
                rendered = render_ansi_summary(report.summary, color=use_color) + "\n"
            _write_output(rendered, args.output, out_stream)
            if args.fail_on_risk and report.summary.has_risk_changes:
                return 1
            return 0
    except OSError as exc:
        err_stream.write(f"Error writing output: {exc}\n")
        return 2

    return 0
