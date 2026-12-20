"""Step 5 tests: embed_question in askdoc/store/embed.py.
Case and requirement ids (C1, R3, ...) refer to steps/05-question.md.

Tests marked "real model" load BAAI/bge-m3 from the cache. The others use a fake.
"""

from pathlib import Path

import numpy as np
import pytest

from askdoc import config
from askdoc.ingest.chunk import Piece, chunk_pages, count_tokens
from askdoc.ingest.read import read_pdf
from askdoc.store import embed
from askdoc.store.embed import embed_pieces, embed_question

CLEAN = Path(__file__).resolve().parent.parent / "samples" / "sample_clean.pdf"


class FakeEmbedTexts:
    """Stands in for embed_texts: records what it was given, returns one row per text."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, texts: list[str]) -> np.ndarray:
        self.calls.append(list(texts))
        return np.ones((len(texts), 1024), dtype=np.float32) / 32  # length 1


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedTexts:
    model = FakeEmbedTexts()
    monkeypatch.setattr(embed, "embed_texts", model)
    return model


# --- fake model ----------------------------------------------------------------------------


def test_r4_question_limit_in_config() -> None:
    assert config.QUESTION_MAX_TOKENS == 300


def test_r2_query_prefix_goes_first(fake: FakeEmbedTexts, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "EMBED_QUERY_PREFIX", "query: ")
    embed_question("How much is the scholarship?")
    assert fake.calls == [["query: How much is the scholarship?"]]


def test_r1_returns_one_vector_not_a_table(fake: FakeEmbedTexts) -> None:
    vector = embed_question("How much?")
    assert vector.shape == (1024,)


@pytest.mark.parametrize("question", ["", "   ", "\n\t  \n"])
def test_c2_r5_empty_question_is_an_error(fake: FakeEmbedTexts, question: str) -> None:
    with pytest.raises(ValueError, match="empty"):
        embed_question(question)
    assert fake.calls == []


def test_c3_spaces_and_line_breaks_collapsed(fake: FakeEmbedTexts) -> None:
    embed_question("  How   much\n is the\tscholarship? \n")
    assert fake.calls == [["How much is the scholarship?"]]


def test_c4_decomposed_bengali_becomes_nfc(fake: FakeEmbedTexts) -> None:
    decomposed = "\u0995\u09c7\u09be\u09a8"  # কোন with ো typed as ে + া
    embed_question(decomposed)
    assert fake.calls == [["\u0995\u09cb\u09a8"]]


def test_c5_r5_too_long_question_is_an_error(fake: FakeEmbedTexts) -> None:
    question = "What is the rule about this? " * 60  # 420 tokens after cleaning
    with pytest.raises(ValueError, match=r"\d+ tokens.*300"):
        embed_question(question)
    assert fake.calls == []


def test_r3_tokens_counted_after_cleaning(
    fake: FakeEmbedTexts, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean = "How much is the scholarship per month?"
    monkeypatch.setattr(config, "QUESTION_MAX_TOKENS", count_tokens(clean))
    embed_question("   " + clean.replace(" ", "     ") + "\n\n\n")  # extra spaces don't count
    assert fake.calls == [[clean]]


# --- real model ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def clean_pieces() -> list[Piece]:
    return chunk_pages(read_pdf(CLEAN))


@pytest.fixture(scope="module")
def clean_vectors(clean_pieces: list[Piece]) -> np.ndarray:
    return embed_pieces(clean_pieces)


def test_r1_real_vector_has_length_one() -> None:
    vector = embed_question("বৃত্তি কত টাকা মাসে?")
    assert vector.shape == (1024,)
    assert vector.dtype == np.float32
    assert np.isclose(np.linalg.norm(vector), 1.0, atol=1e-5)


@pytest.mark.parametrize(
    ("question", "heading"),
    [
        ("How much is the scholarship per month?", "Payment"),  # English
        ("বৃত্তি কত টাকা মাসে?", "Payment"),  # Bengali
        ("What CGPA do I need?", "Eligibility"),  # English, Bengali answer in the piece
        ("scholarship নবায়ন কখন করতে হয়?", "Renewal"),  # mixed
    ],
)
def test_c1_c7_question_finds_its_piece(
    question: str, heading: str, clean_pieces: list[Piece], clean_vectors: np.ndarray
) -> None:
    scores = clean_vectors @ embed_question(question)
    assert clean_pieces[int(np.argmax(scores))].heading == heading


def test_c6_banglish_is_embedded_without_error() -> None:
    assert embed_question("britti koto taka?").shape == (1024,)
