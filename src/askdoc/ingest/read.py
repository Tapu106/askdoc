"""Read one PDF into plain text, one entry per page, with a verdict on how cleanly it came out."""

import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pymupdf

from askdoc.report import code_block, write_report

Verdict = Literal["OK", "EMPTY", "LEGACY_FONT", "CHECK"]

# Bijoy/SutonnyMJ write very common Bengali signs (for example ে as † or ‡) with these characters.
LEGACY_MARKERS = frozenset("†‡ˆ‰ŠŒ¨¯")
LEGACY_MIN_MARKERS = 3
LEGACY_MIN_SHARE = 0.01  # markers per letter on the page
MAX_EXAMPLES = 5


class ReadError(Exception):
    """The file cannot be read at all."""


@dataclass(frozen=True)
class Page:
    source: str  # file name only
    number: int  # 1-based, matches the page number a reader sees
    text: str
    verdict: Verdict
    note: str  # empty when verdict is OK


def read_pdf(path: Path) -> list[Page]:
    """Return every page of the PDF, in order, including empty ones."""
    with open_pdf(path) as doc:
        pages = []
        for number, pdf_page in enumerate(doc.pages(), start=1):
            text = clean_text(pdf_page.get_text("text", sort=True))
            verdict, note = judge(text)
            pages.append(Page(path.name, number, text, verdict, note))
    return pages


def open_pdf(path: Path) -> pymupdf.Document:
    if not path.is_file():
        raise ReadError(f"{path.name}: file not found")
    try:
        doc = pymupdf.open(path)
    except Exception as error:  # PyMuPDF raises several error types for unreadable files
        raise ReadError(f"{path.name}: cannot open, not a valid PDF") from error

    problem = None
    if not doc.is_pdf:  # PyMuPDF also opens text and image files
        problem = "not a PDF"
    elif doc.needs_pass:
        problem = "password protected, not supported"
    elif doc.page_count == 0:
        problem = "has no pages"
    if problem:
        doc.close()
        raise ReadError(f"{path.name}: {problem}")
    return doc


def clean_text(raw: str) -> str:
    """NFC-normalize, trim line ends, drop blank lines at the start and end. Keep line breaks."""
    lines = [line.rstrip() for line in unicodedata.normalize("NFC", raw).splitlines()]
    return "\n".join(lines).strip("\n")


def judge(text: str) -> tuple[Verdict, str]:
    """Return the page verdict and a one-line note, checking the most serious problem first."""
    if not text.strip():
        return "EMPTY", "no text on this page; likely a scanned image, needs OCR (out of scope)"

    markers = count_legacy_markers(text)
    letters = sum(ch.isalpha() for ch in text)
    if markers >= LEGACY_MIN_MARKERS and markers >= LEGACY_MIN_SHARE * letters:
        return (
            "LEGACY_FONT",
            f"looks like Bijoy/SutonnyMJ text ({markers} marker characters); "
            "re-export the PDF with a Unicode Bengali font",
        )

    bad_words = find_misordered_words(text)
    if bad_words:
        examples = ", ".join(bad_words[:MAX_EXAMPLES])
        return "CHECK", f"words starting with a sign or hasanta: {len(bad_words)} ({examples})"

    return "OK", ""


def count_legacy_markers(text: str) -> int:
    return sum(ch in LEGACY_MARKERS for ch in text)


def find_misordered_words(text: str) -> list[str]:
    """Words whose first character is a Bengali sign (vowel sign, hasanta, nukta, ঁ ং ঃ).

    Such a sign always follows a letter, so a word starting with one means the letters
    came out of the PDF in the wrong order.
    """
    return [
        word
        for word in text.split()
        if is_bengali(word[0]) and unicodedata.category(word[0]).startswith("M")
    ]


def is_bengali(ch: str) -> bool:
    return "\u0980" <= ch <= "\u09ff"


def count_scripts(text: str) -> tuple[int, int]:
    """Count (bengali, latin) letters, for the command output."""
    bengali = sum(is_bengali(ch) and ch.isalpha() for ch in text)
    latin = sum(ch.isascii() and ch.isalpha() for ch in text)
    return bengali, latin


def pages_report(pages: list[Page]) -> str:
    """Markdown report: a table of all pages, then each page's details and full text."""
    lines = [
        f"# {pages[0].source}: pages",
        "",
        summary(pages),
        "",
        "| Page | Verdict | Bengali letters | Latin letters |",
        "|---:|---|---:|---:|",
    ]
    for page in pages:
        bengali, latin = count_scripts(page.text)
        lines.append(f"| {page.number} | {page.verdict} | {bengali} | {latin} |")
    for page in pages:
        bengali, latin = count_scripts(page.text)
        lines += ["", f"## Page {page.number} · {page.verdict}", ""]
        lines.append(f"Bengali letters: {bengali} · Latin letters: {latin}")
        if page.note:
            lines += ["", f"Note: {page.note}"]
        lines += ["", code_block(page.text) if page.text else "(no text)"]
    return "\n".join(lines) + "\n"


def summary(pages: list[Page]) -> str:
    """One line, for example: x.pdf: 3 pages, 2 OK, 1 EMPTY."""
    verdicts = [page.verdict for page in pages]
    counts = [f"{verdicts.count(v)} {v}" for v in ("OK", "CHECK", "LEGACY_FONT", "EMPTY")]
    return ", ".join(
        [f"{pages[0].source}: {len(pages)} pages", *(c for c in counts if c[0] != "0")]
    )


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m askdoc.ingest.read <file.pdf>", file=sys.stderr)
        return 2
    try:
        pages = read_pdf(Path(args[0]))
    except ReadError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    path = write_report(pages[0].source, "pages", pages_report(pages))
    print(summary(pages))
    print(f"report: {path.as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
