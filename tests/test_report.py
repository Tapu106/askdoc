"""Step 2a tests: Markdown report files written by the read and chunk commands.
Case and requirement ids (C1, R3, ...) refer to steps/02a-report.md.
"""

import subprocess
import sys
from pathlib import Path

from askdoc.ingest.chunk import chunk_pages, pieces_report
from askdoc.ingest.read import Page, pages_report, read_pdf

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
CLEAN = SAMPLES / "sample_clean.pdf"
PROBLEMS = SAMPLES / "sample_problems.pdf"
LONG = SAMPLES / "sample_long.pdf"


def run(module: str, pdf: Path | str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", f"askdoc.ingest.{module}", str(pdf)],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def in_code_block(report: str, text: str) -> bool:
    """True if text appears exactly, on its own lines, right after a ``` fence line."""
    lines = report.split("\n")
    first, size = text.split("\n")[0], len(text.split("\n"))
    for i, line in enumerate(lines):
        if line == first and i > 0 and lines[i - 1].startswith("```"):
            return "\n".join(lines[i : i + size]) == text
    return False


# --- Cases ---------------------------------------------------------------


def test_c1_c6_chunk_command_writes_report_and_short_summary(tmp_path: Path) -> None:
    result = run("chunk", LONG, tmp_path)  # tmp_path has no output/ folder yet
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "sample_long.pdf: 2 pages, 4 pieces, 0 skipped",
        "report: output/sample_long.chunks.md",
    ]
    assert (tmp_path / "output" / "sample_long.chunks.md").is_file()


def test_c1_read_command_writes_report_and_short_summary(tmp_path: Path) -> None:
    result = run("read", CLEAN, tmp_path)
    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "sample_clean.pdf: 3 pages, 2 OK, 1 EMPTY",
        "report: output/sample_clean.pages.md",
    ]
    assert (tmp_path / "output" / "sample_clean.pages.md").is_file()


def test_c2_skipped_pages_are_counted_and_listed(tmp_path: Path) -> None:
    result = run("chunk", PROBLEMS, tmp_path)
    assert result.stdout.splitlines()[0] == "sample_problems.pdf: 3 pages, 2 pieces, 1 skipped"
    report = (tmp_path / "output" / "sample_problems.chunks.md").read_text()
    assert "LEGACY_FONT" in report
    assert "looks like Bijoy/SutonnyMJ text" in report  # the page note


def test_c3_markdown_symbols_are_shown_as_written() -> None:
    text = "Fees | 2026\n\nPrice *5* taka | #1 _fast_ lane."
    page = Page("note.pdf", 1, text, "OK", "")
    report = pieces_report([page], chunk_pages([page]))
    assert in_code_block(report, "Price *5* taka | #1 _fast_ lane.")
    assert "| Fees \\| 2026 |" in report  # a | in a table cell is escaped
    assert in_code_block(pages_report([page]), text)


def test_c4_rerun_replaces_the_report(tmp_path: Path) -> None:
    run("chunk", LONG, tmp_path)
    first = (tmp_path / "output" / "sample_long.chunks.md").read_bytes()
    run("chunk", LONG, tmp_path)
    assert (tmp_path / "output" / "sample_long.chunks.md").read_bytes() == first


def test_c5_unreadable_file_writes_no_report(tmp_path: Path) -> None:
    for module in ("read", "chunk"):
        result = run(module, tmp_path / "missing.pdf", tmp_path)
        assert result.returncode == 1
        assert result.stderr.startswith("error: missing.pdf")
        assert "Traceback" not in result.stderr
    assert not (tmp_path / "output").exists()


# --- Requirements --------------------------------------------------------


def test_r1_pages_report_has_full_text_and_details() -> None:
    pages = read_pdf(LONG)
    report = pages_report(pages)
    assert report.startswith("# sample_long.pdf: pages\n")
    assert len(pages[0].text) > 400  # longer than the old console preview
    for page in pages:
        assert in_code_block(report, page.text)
    assert "## Page 1 · OK" in report
    assert "Bengali letters:" in report and "Latin letters:" in report

    problems = pages_report(read_pdf(PROBLEMS))
    assert "## Page 2 · CHECK" in problems
    assert "words starting with a sign or hasanta: 3" in problems


def test_r2_r3_chunks_report_has_table_and_every_piece() -> None:
    pages = read_pdf(LONG)
    pieces = chunk_pages(pages)
    report = pieces_report(pages, pieces)
    assert report.startswith("# sample_long.pdf: pieces\n")
    assert "| Piece | Page | Heading | Tokens |" in report
    assert "| 1 | 1 | Hostel Rules | 300 |" in report
    assert "## Piece 1 · page 1 · Hostel Rules · 300 tokens" in report
    for piece in pieces:
        assert in_code_block(report, piece.text)  # line breaks kept
        prefix = piece.embed_text.removesuffix(piece.text)
        assert f"Prefix: `{prefix}`" in report  # what gets added before embedding
    assert "Skipped pages: none" in report


def test_r5_output_folder_is_gitignored() -> None:
    result = subprocess.run(["git", "check-ignore", "-q", "output/sample_long.chunks.md"], cwd=ROOT)
    assert result.returncode == 0


def test_r6_same_pages_give_the_same_report() -> None:
    pages = read_pdf(CLEAN)
    pieces = chunk_pages(pages)
    assert pages_report(pages) == pages_report(read_pdf(CLEAN))
    assert pieces_report(pages, pieces) == pieces_report(pages, chunk_pages(pages))
