"""Step 5 tests: embed_question in askdoc/store/embed.py.
Case and requirement ids (C1, R3, ...) refer to steps/05-question.md.

Tests marked "real model" load BAAI/bge-m3 from the cache. The others use a fake.
Step 10: the model is passed in, and question mistakes raise AskdocError, not ValueError.
"""

from pathlib import Path

import numpy as np
import pytest
from askdoc.domain import AskdocError
from conftest import FakeEmbedder

from askdoc import config
from askdoc.ingest.chunk import Piece, chunk_pages, count_tokens
from askdoc.ingest.read import read_pdf
from askdoc.store.embed import SentenceEmbedder, embed_pieces, embed_question

CLEAN = Path(__file__).resolve().parent.parent / "samples" / "sample_clean.pdf"


@pytest.fixture
def fake() -> FakeEmbedder:
    return FakeEmbedder()


# --- fake model ----------------------------------------------------------------------------


def test_r4_question_limit_in_config() -> None:
    assert config.QUESTION_MAX_TOKENS == 300


def test_r2_query_prefix_goes_first(fake: FakeEmbedder, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "EMBED_QUERY_PREFIX", "query: ")
    embed_question("How much is the scholarship?", fake)
    assert fake.calls == [["query: How much is the scholarship?"]]


def test_r1_returns_one_vector_not_a_table(fake: FakeEmbedder) -> None:
    vector = embed_question("How much?", fake)
    assert vector.shape == (1024,)


@pytest.mark.parametrize("question", ["", "   ", "\n\t  \n"])
def test_c2_r5_empty_question_is_an_error(fake: FakeEmbedder, question: str) -> None:
    with pytest.raises(AskdocError, match="empty"):
        embed_question(question, fake)
    assert fake.calls == []


def test_c3_spaces_and_line_breaks_collapsed(fake: FakeEmbedder) -> None:
    embed_question("  How   much\n is the\tscholarship? \n", fake)
    assert fake.calls == [["How much is the scholarship?"]]


def test_c4_decomposed_bengali_becomes_nfc(fake: FakeEmbedder) -> None:
    decomposed = "\u0995\u09c7\u09be\u09a8"  # কোন with ো typed as ে + া
    embed_question(decomposed, fake)
    assert fake.calls == [["\u0995\u09cb\u09a8"]]


def test_c5_r5_too_long_question_is_an_error(fake: FakeEmbedder) -> None:
    question = "What is the rule about this? " * 60  # 420 tokens after cleaning
    with pytest.raises(AskdocError, match=r"\d+ tokens.*300"):
        embed_question(question, fake)
    assert fake.calls == []


def test_r3_tokens_counted_after_cleaning(
    fake: FakeEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean = "How much is the scholarship per month?"
    monkeypatch.setattr(config, "QUESTION_MAX_TOKENS", count_tokens(clean))
    embed_question("   " + clean.replace(" ", "     ") + "\n\n\n", fake)  # extra spaces don't count
    assert fake.calls == [[clean]]


# --- real model ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def clean_pieces() -> list[Piece]:
    return chunk_pages(read_pdf(CLEAN))


@pytest.fixture(scope="module")
def clean_vectors(clean_pieces: list[Piece], real_embedder: SentenceEmbedder) -> np.ndarray:
    return embed_pieces(clean_pieces, real_embedder)


def test_r1_real_vector_has_length_one(real_embedder: SentenceEmbedder) -> None:
    vector = embed_question("বৃত্তি কত টাকা মাসে?", real_embedder)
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
    question: str,
    heading: str,
    clean_pieces: list[Piece],
    clean_vectors: np.ndarray,
    real_embedder: SentenceEmbedder,
) -> None:
    scores = clean_vectors @ embed_question(question, real_embedder)
    assert clean_pieces[int(np.argmax(scores))].heading == heading


def test_c6_banglish_is_embedded_without_error(real_embedder: SentenceEmbedder) -> None:
    assert embed_question("britti koto taka?", real_embedder).shape == (1024,)
