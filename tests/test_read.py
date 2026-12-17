"""Step 1 tests: askdoc/ingest/read.py.
Case and requirement ids (C1, R3, ...) refer to steps/01-read-pdf.md.

The sample PDFs and what each page holds are described in samples/README.md.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from askdoc.ingest.read import Page, ReadError, read_pdf

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
CLEAN = SAMPLES / "sample_clean.pdf"
PROBLEMS = SAMPLES / "sample_problems.pdf"
LOCKED = SAMPLES / "sample_locked.pdf"
NO_PAGES = SAMPLES / "sample_no_pages.pdf"


@pytest.fixture(scope="module")
def clean() -> list[Page]:
    return read_pdf(CLEAN)


@pytest.fixture(scope="module")
def problems() -> list[Page]:
    return read_pdf(PROBLEMS)


# --- Cases ---------------------------------------------------------------


def test_c1_clean_bengali_and_english_page_is_ok(clean: list[Page]) -> None:
    page = clean[0]
    assert page.verdict == "OK"
    assert page.note == ""
    assert "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।" in page.text
    assert "Payment is made on the 10th of each month." in page.text


def test_c1_footnote_marks_do_not_look_like_legacy_font(clean: list[Page]) -> None:
    page = clean[2]  # has one † and one © next to proper Bengali
    assert "†" in page.text
    assert page.verdict == "OK"


def test_c2_bijoy_page_is_legacy_font(problems: list[Page]) -> None:
    page = problems[0]
    assert page.verdict == "LEGACY_FONT"
    assert "unicode" in page.note.lower()


def test_c3_blank_page_is_empty(clean: list[Page]) -> None:
    page = clean[1]
    assert page.verdict == "EMPTY"
    assert page.text.strip() == ""


def test_c4_wrong_letter_order_is_check(problems: list[Page]) -> None:
    page = problems[1]
    assert page.verdict == "CHECK"
    assert "3" in page.note
    for bad_word in ["িক", "্কর", "োন"]:  # vowel sign, hasanta, o-sign first
        assert bad_word in page.note


def test_c5_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ReadError, match="missing.pdf"):
        read_pdf(tmp_path / "missing.pdf")


def test_c5_corrupt_pdf_raises(tmp_path: Path) -> None:
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"not a pdf at all")
    with pytest.raises(ReadError, match="broken.pdf"):
        read_pdf(path)


def test_c5_non_pdf_file_raises(tmp_path: Path) -> None:
    # PyMuPDF happily opens plain text files, so this must be checked explicitly.
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    with pytest.raises(ReadError, match="notes.txt"):
        read_pdf(path)


def test_c6_password_pdf_raises() -> None:
    with pytest.raises(ReadError, match="(?i)password"):
        read_pdf(LOCKED)


def test_c7_zero_page_pdf_raises() -> None:
    with pytest.raises(ReadError, match="sample_no_pages.pdf"):
        read_pdf(NO_PAGES)


# --- Requirements --------------------------------------------------------


def test_r1_r2_r5_all_pages_in_order_with_one_verdict_each(
    clean: list[Page], problems: list[Page]
) -> None:
    assert [p.number for p in clean] == [1, 2, 3]
    assert [p.verdict for p in clean] == ["OK", "EMPTY", "OK"]
    assert [p.number for p in problems] == [1, 2, 3]
    assert [p.verdict for p in problems] == ["LEGACY_FONT", "CHECK", "OK"]


def test_r2_source_is_file_name_only(clean: list[Page]) -> None:
    assert {p.source for p in clean} == {"sample_clean.pdf"}


def test_r3_text_is_nfc_normalized(problems: list[Page]) -> None:
    page = problems[2]  # সোনার stored as ে + া in the PDF
    assert "সোনার" in page.text  # সোনার with composed ো
    assert "ো" not in page.text


def test_r4_line_breaks_kept_and_line_ends_trimmed(clean: list[Page]) -> None:
    lines = clean[0].text.splitlines()
    assert "Scholarship Policy" in lines
    assert "Eligibility" in lines
    assert "Payment" in lines
    assert all(line == line.rstrip() for line in lines)


def test_r6_same_input_same_output() -> None:
    assert read_pdf(PROBLEMS) == read_pdf(PROBLEMS)


def test_r7_read_prints_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    read_pdf(CLEAN)
    with pytest.raises(ReadError):
        read_pdf(tmp_path / "missing.pdf")
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_r8_command_reports_each_page(tmp_path: Path) -> None:
    # Since step 2a the details go to a report file; the console shows a summary.
    result = subprocess.run(
        [sys.executable, "-m", "askdoc.ingest.read", str(CLEAN)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    report = (tmp_path / "output" / "sample_clean.pages.md").read_text()
    for expected in ["Page 1", "Page 2", "Page 3", "OK", "EMPTY", "Scholarship Policy"]:
        assert expected in report


def test_r8_command_reports_error_without_traceback(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "askdoc.ingest.read", str(tmp_path / "missing.pdf")],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "missing.pdf" in result.stderr
    assert "Traceback" not in result.stderr
