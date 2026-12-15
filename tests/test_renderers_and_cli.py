"""Tests for HTML, Markdown, ANSI, JSON renderers and CLI behavior."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

from redline_diff.cli import main
from redline_diff.engine import compare_files, compare_texts
from redline_diff.renderers import (
    render_ansi,
    render_html,
    render_json,
    render_markdown,
)


def test_html_renderer_is_self_contained_and_escapes_html() -> None:
    old_doc = (
        "Customer shall pay <script>alert(1)</script> fees of $100 "
        "in accordance with the schedule on 2025-01-01."
    )
    new_doc = (
        "Customer shall pay standard fees of $200 in accordance with the schedule on 2026-01-01."
    )
    report = compare_texts(old_doc, new_doc, old_label="old.txt", new_label="new.txt")
    doc = render_html(report, title="Custom <Title>")

    assert "<!DOCTYPE html>" in doc
    assert "@media print" in doc
    assert "<title>Custom &lt;Title&gt;</title>" in doc
    assert "<script>" not in doc
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in doc
    assert "<del>2025-01-01</del><ins>2026-01-01</ins>" in doc
    assert "<del>$100</del><ins>$200</ins>" in doc
    assert "Risk-Term Summary" in doc


def test_markdown_renderer_uses_clean_strikethrough_and_bold() -> None:
    old_doc = "Section 1\n\nNotice period is 30 days."
    new_doc = "Section 1\n\nNotice period is 60 days."
    report = compare_texts(old_doc, new_doc)
    md = render_markdown(report, only_changes=True)

    assert "~~30~~**60**" in md
    assert "Section 1" not in md.split("## Redline Text", 1)[1]
    assert "## Change Summary" in md


def test_ansi_renderer_color_and_no_color_modes() -> None:
    report = compare_texts("Liability cap is $10,000.", "Liability cap is $25,000.")
    colored = render_ansi(report, color=True)
    plain = render_ansi(report, color=False)

    assert "\x1b[31;9m$10,000\x1b[0m" in colored
    assert "\x1b[32;1;4m$25,000\x1b[0m" in colored
    assert "\x1b[" not in plain
    assert "[-$10,000-]" in plain
    assert "{+$25,000+}" in plain


def test_json_renderer_and_compare_files(tmp_path: Path) -> None:
    f1 = tmp_path / "v1.txt"
    f2 = tmp_path / "v2.txt"
    f1.write_text("The API MUST return JSON.\n", encoding="utf-8")
    f2.write_text("The API MUST NOT return XML.\n", encoding="utf-8")

    report = compare_files(f1, f2)
    payload = json.loads(render_json(report))
    assert payload["old_label"] == "v1.txt"
    assert payload["new_label"] == "v2.txt"
    assert payload["summary"]["paragraphs_modified"] == 1
    assert any(
        h["term"] == "MUST NOT" and h["delta"] == 1 for h in payload["summary"]["risk_terms"]
    )


def test_cli_diff_html_output_file_and_fail_on_diff(tmp_path: Path) -> None:
    old_f = tmp_path / "policy_v1.md"
    new_f = tmp_path / "policy_v2.md"
    out_html = tmp_path / "out" / "redline.html"
    old_f.write_text("# Policy\n\nRetention period is 90 days.\n", encoding="utf-8")
    new_f.write_text("# Policy\n\nRetention period is 30 days.\n", encoding="utf-8")

    stdout = io.StringIO()
    stderr = io.StringIO()
    rc = main(
        [
            "diff",
            str(old_f),
            str(new_f),
            "--format",
            "html",
            "-o",
            str(out_html),
            "--fail-on-diff",
        ],
        stdout=stdout,
        stderr=stderr,
    )
    assert rc == 1
    assert stderr.getvalue() == ""
    assert out_html.exists()
    html_text = out_html.read_text(encoding="utf-8")
    assert "<del>90</del><ins>30</ins>" in html_text


def test_cli_summary_json_and_fail_on_risk(tmp_path: Path) -> None:
    old_f = tmp_path / "a.txt"
    new_f = tmp_path / "b.txt"
    old_f.write_text("Cap is $10,000 under Delaware governing law.\n", encoding="utf-8")
    new_f.write_text("Cap is $50,000 under New York governing law.\n", encoding="utf-8")

    stdout = io.StringIO()
    stderr = io.StringIO()
    rc = main(
        ["summary", str(old_f), str(new_f), "--format", "json", "--fail-on-risk"],
        stdout=stdout,
        stderr=stderr,
    )
    assert rc == 1
    data = json.loads(stdout.getvalue())
    assert data["monetary_figures"]["added"] == ["$50,000"]
    assert data["monetary_figures"]["removed"] == ["$10,000"]

    # Identical documents with --fail-on-risk must exit 0.
    stdout2 = io.StringIO()
    rc2 = main(
        ["summary", str(old_f), str(old_f), "--format", "text", "--no-color", "--fail-on-risk"],
        stdout=stdout2,
        stderr=stderr,
    )
    assert rc2 == 0
    assert "Similarity : 100.0%" in stdout2.getvalue()


def test_cli_supports_stdin_and_reports_errors_cleanly(tmp_path: Path) -> None:
    new_f = tmp_path / "revised.txt"
    new_f.write_text("Fee is $200.\n", encoding="utf-8")

    # Stdin as old_file
    stdout = io.StringIO()
    stderr = io.StringIO()
    rc = main(
        ["diff", "-", str(new_f), "--format", "markdown", "--no-summary"],
        stdin=io.StringIO("Fee is $100.\n"),
        stdout=stdout,
        stderr=stderr,
    )
    assert rc == 0
    assert "~~$100~~**$200**" in stdout.getvalue()

    # Dual stdin rejected with exit code 2
    err_dual = io.StringIO()
    assert main(["diff", "-", "-"], stdout=io.StringIO(), stderr=err_dual) == 2
    assert "cannot read both" in err_dual.getvalue()

    # Missing file rejected with exit code 2
    err_missing = io.StringIO()
    assert (
        main(
            ["diff", str(tmp_path / "nope.txt"), str(new_f)],
            stdout=io.StringIO(),
            stderr=err_missing,
        )
        == 2
    )
    assert "File not found" in err_missing.getvalue()

    # Directory input rejected with exit code 2
    err_dir = io.StringIO()
    assert main(["diff", str(tmp_path), str(new_f)], stdout=io.StringIO(), stderr=err_dir) == 2
    assert "directory" in err_dir.getvalue()


def test_python_module_help_invocation() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "redline_diff", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "redline-diff" in proc.stdout
    assert "diff" in proc.stdout
    assert "summary" in proc.stdout
