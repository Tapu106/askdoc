"""Step 2 tests: askdoc/ingest/chunk.py.
Case and requirement ids (C1, R3, ...) refer to steps/02-chunk.md.

The sample PDFs and what each page holds are described in samples/README.md.
The first run downloads the tokenizer (about 17 MB) and caches it.
"""

import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from askdoc import config
from askdoc.ingest.chunk import Piece, chunk_pages, count_tokens, split_sentences
from askdoc.ingest.read import Page, read_pdf

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
CLEAN = SAMPLES / "sample_clean.pdf"
PROBLEMS = SAMPLES / "sample_problems.pdf"
LONG = SAMPLES / "sample_long.pdf"


def page(text: str, number: int = 1, verdict: str = "OK") -> Page:
    """A hand-written page, for edge cases the sample PDFs do not hold."""
    return Page("note.pdf", number, text, verdict, "")


def flat(text: str) -> str:
    return " ".join(text.split())


@pytest.fixture(scope="module")
def clean_pages() -> list[Page]:
    return read_pdf(CLEAN)


@pytest.fixture(scope="module")
def long_pages() -> list[Page]:
    return read_pdf(LONG)


@pytest.fixture(scope="module")
def clean(clean_pages: list[Page]) -> list[Piece]:
    return chunk_pages(clean_pages)


@pytest.fixture(scope="module")
def long(long_pages: list[Page]) -> list[Piece]:
    return chunk_pages(long_pages)


@pytest.fixture(scope="module")
def problems() -> list[Piece]:
    return chunk_pages(read_pdf(PROBLEMS))


# --- Cases ---------------------------------------------------------------


def test_c1_section_that_fits_is_one_piece(clean: list[Piece]) -> None:
    assert [(p.page, p.heading) for p in clean] == [
        (1, "Eligibility"),
        (1, "Payment"),
        (3, "Renewal"),
    ]
    assert clean[0].text == "ন্যূনতম সিজিপিএ ৩.৫০ থাকতে হবে। Applicants must be full-time students."
    # two short paragraphs of one section are packed into one piece, one per line
    assert clean[1].text == (
        "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Payment is made on the 10th of each month.\n"
        "আবেদন ফি ৫০০ টাকা। The fee is non-refundable."
    )


def test_c2_long_section_splits_with_one_sentence_overlap(long: list[Piece]) -> None:
    hostel = [p for p in long if p.page == 1]
    assert len(hostel) >= 2
    assert all(p.heading == "Hostel Rules" for p in hostel)
    for before, after in zip(hostel, hostel[1:], strict=False):
        assert split_sentences(after.text)[0] == split_sentences(before.text)[-1]


def test_c3_giant_sentence_is_cut_between_words() -> None:
    words = [f"rule{n}" for n in range(200)]
    pieces = chunk_pages([page(" ".join(words) + ".")], max_tokens=60)
    assert len(pieces) >= 3
    seen = []
    for piece in pieces:
        assert count_tokens(piece.embed_text) <= 60
        for word in piece.text.rstrip(".").split():
            assert word in words  # no word cut in half
            if word not in seen:
                seen.append(word)
    assert seen == words  # nothing lost, order kept


def test_c4_heading_line_becomes_the_prefix(clean: list[Piece]) -> None:
    first = clean[0]
    assert first.heading == "Eligibility"  # "Scholarship Policy" right above it loses
    assert "Eligibility" not in first.text
    assert "Scholarship Policy" not in first.text
    assert first.embed_text == f"sample_clean.pdf › Eligibility: {first.text}"


def test_c5_page_without_heading_keeps_the_earlier_heading(long: list[Piece]) -> None:
    page_two = [p for p in long if p.page == 2]
    assert page_two[0].heading == "Hostel Rules"
    assert page_two[0].text.startswith("রুমের")
    assert page_two[-1].heading == "Library"


def test_c5_no_heading_at_all_uses_file_name_only() -> None:
    [piece] = chunk_pages([page("The office opens at 9 am. It closes at 5 pm.")])
    assert piece.heading == ""
    assert piece.embed_text == "note.pdf: The office opens at 9 am. It closes at 5 pm."


def test_c6_decimal_and_abbreviation_dots_do_not_end_a_sentence() -> None:
    text = "সিজিপিএ ৩.৫০ থাকতে হবে। CGPA must be 3.50 or more. Ask Dr. Rahman, e.g. on Sunday. Done?"
    assert split_sentences(text) == [
        "সিজিপিএ ৩.৫০ থাকতে হবে।",
        "CGPA must be 3.50 or more.",
        "Ask Dr. Rahman, e.g. on Sunday.",
        "Done?",
    ]


def test_c7_mixed_language_sentence_is_kept_whole() -> None:
    assert split_sentences("Students পাবে ৫,০০০ টাকা every month! Apply now।") == [
        "Students পাবে ৫,০০০ টাকা every month!",
        "Apply now।",
    ]


def test_c8_bullet_items_stay_together_one_per_line(long: list[Piece]) -> None:
    items = [
        "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা",
        "Shared room: 2,000 taka per month",
        "Mess advance: 1,500 taka, refunded when you leave",
    ]
    holders = [p for p in long if items[0] in p.text]
    assert holders, "first bullet item missing"
    lines = holders[0].text.split("\n")
    assert all(item in lines for item in items)
    assert {p.heading for p in long} == {"Hostel Rules", "Library"}  # items are not headings


def test_c9_empty_and_legacy_pages_give_no_pieces(
    clean: list[Piece], problems: list[Piece]
) -> None:
    assert 2 not in {p.page for p in clean}  # EMPTY
    assert {p.page for p in problems} == {2, 3}  # page 1 LEGACY_FONT skipped, CHECK page kept


def test_c10_extra_spaces_are_collapsed(clean: list[Piece], long: list[Piece]) -> None:
    assert "বৃত্তি প্রতি বছর" in clean[2].text  # three spaces in the PDF text
    for piece in clean + long:
        assert "  " not in piece.text


def test_c13_no_text_gives_empty_list() -> None:
    assert chunk_pages([page("", verdict="EMPTY")]) == []
    assert chunk_pages([]) == []


# --- Requirements --------------------------------------------------------


def test_r1_r2_fields_order_and_numbering(long: list[Piece]) -> None:
    assert [p.number for p in long] == list(range(1, len(long) + 1))
    assert [p.page for p in long] == sorted(p.page for p in long)
    assert all(p.source == "sample_long.pdf" for p in long)
    assert all(p.text and p.text == p.text.strip() for p in long)


def test_r3_every_sentence_comes_from_its_own_page(
    clean_pages: list[Page], long_pages: list[Page], clean: list[Piece], long: list[Piece]
) -> None:
    for pages, pieces in ((clean_pages, clean), (long_pages, long)):
        page_text = {p.number: flat(p.text) for p in pages}
        for piece in pieces:
            for sentence in split_sentences(piece.text):
                assert sentence in page_text[piece.page], (piece.number, sentence)


def test_r3_r6_no_overlap_across_sections(long: list[Piece]) -> None:
    library = next(p for p in long if p.heading == "Library")
    before = long[library.number - 2]
    assert split_sentences(library.text)[0] != split_sentences(before.text)[-1]
    assert "Students may borrow up to 3 books" in library.text
    assert "Damage to furniture" not in library.text


def test_r4_pieces_stay_within_the_token_limit(
    clean: list[Piece], long: list[Piece], problems: list[Piece]
) -> None:
    for piece in clean + long + problems:
        assert count_tokens(piece.embed_text) <= config.CHUNK_MAX_TOKENS


def test_r4_count_tokens_uses_the_model_tokenizer() -> None:
    assert count_tokens("Applicants must be full-time students.") == 10
    assert count_tokens("ন্যূনতম সিজিপিএ ৩.৫০ থাকতে হবে।") == 15  # Bengali: 3 tokens per word


def test_r4_both_candidate_models_count_the_same() -> None:
    from tokenizers import Tokenizer

    text = "sample_clean.pdf › Payment: বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Paid on the 10th."
    bge = Tokenizer.from_pretrained("BAAI/bge-m3").encode(text, add_special_tokens=False)
    e5 = Tokenizer.from_pretrained("intfloat/multilingual-e5-small").encode(
        text, add_special_tokens=False
    )
    assert bge.ids == e5.ids


def test_r5_small_parts_are_packed_not_one_piece_per_paragraph(long: list[Piece]) -> None:
    hostel_on_page_one = [p for p in long if p.page == 1]
    assert len(hostel_on_page_one) <= 3  # 8 paragraphs and a list, packed into a few pieces


def test_r8_text_is_nfc(clean: list[Piece], long: list[Piece], problems: list[Piece]) -> None:
    for piece in clean + long + problems:
        assert unicodedata.is_normalized("NFC", piece.text)


def test_r9_same_pages_give_same_pieces(long_pages: list[Page], long: list[Piece]) -> None:
    assert chunk_pages(long_pages) == long


def test_r10_chunk_pages_prints_nothing(
    long_pages: list[Page], capsys: pytest.CaptureFixture[str]
) -> None:
    chunk_pages(long_pages)
    assert capsys.readouterr() == ("", "")


def test_r10_command_reports_pieces_and_skipped_pages(tmp_path: Path) -> None:
    # Since step 2a the details go to a report file; the console shows a summary.
    result = subprocess.run(
        [sys.executable, "-m", "askdoc.ingest.chunk", str(PROBLEMS)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    report = (tmp_path / "output" / "sample_problems.chunks.md").read_text()
    assert "## Skipped pages" in report and "| 1 | LEGACY_FONT |" in report
    assert "Piece 1" in report and "Payment" in report and "tokens" in report


def test_r10_command_error_is_short_and_clear() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "askdoc.ingest.chunk", "missing.pdf"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "missing.pdf" in result.stderr
    assert "Traceback" not in result.stderr


def test_r11_settings_live_in_config() -> None:
    assert config.CHUNK_MAX_TOKENS == 300
    assert config.CHUNK_OVERLAP_SENTENCES == 1
    assert config.TOKENIZER_NAME == "BAAI/bge-m3"
