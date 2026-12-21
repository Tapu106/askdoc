"""Step 9 acceptance: the 11 test questions from the plan, on the real sample PDFs.
Case and requirement ids (C1, R3, ...) refer to steps/09-acceptance.md.

Search-only tests use the real embedding model and always run.
Full-pipeline tests also call the local Ollama and run only with ASKDOC_LIVE=1.
"""

import os
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

import pytest
from askdoc.add import add_file

from askdoc import main
from askdoc.answer.ask import AskError, OllamaLLM
from askdoc.store.db import connect
from askdoc.store.embed import SentenceEmbedder
from askdoc.store.search import NOT_FOUND, search, top_pieces

ROOT = Path(__file__).resolve().parent.parent
BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


class Question(NamedTuple):
    number: int
    text: str
    languages: str  # question → where the fact is written
    source: str
    page: int
    facts: tuple[tuple[str, ...], ...]  # every group must match, any word of a group will do


QUESTIONS = [
    Question(1, "How many books can a student borrow?", "EN → EN", "sample_long.pdf", 2, (("3",),)),
    Question(
        2,
        "Which days does the hostel provost meet students?",
        "EN → EN",
        "sample_long.pdf",
        1,
        (("sunday",), ("tuesday",)),
    ),
    Question(
        3,
        "On which day of the month is the scholarship paid?",
        "EN → EN",
        "sample_clean.pdf",
        1,
        (("10",),),
    ),
    Question(4, "বৃত্তির পরিমাণ কত?", "BN → BN", "sample_clean.pdf", 1, (("5,000", "5000"),)),
    Question(5, "হোস্টেলে প্রবেশের শেষ সময় কখন?", "BN → BN", "sample_long.pdf", 1, (("10",),)),
    Question(6, "বৃত্তি কত দিন পর পর নবায়ন করতে হয়?", "BN → BN", "sample_clean.pdf", 3, (("বছর",),)),
    Question(
        7,
        "How much is the scholarship application fee?",
        "EN → BN",
        "sample_clean.pdf",
        1,
        (("500",),),
    ),
    Question(8, "What are the library opening hours?", "EN → BN", "sample_long.pdf", 2, (("8",),)),
    Question(
        9,
        "অতিথিরা কখন কমন রুমে আসতে পারে?",
        "BN → EN",
        "sample_long.pdf",
        1,
        (("4",), ("7",), ("দুপুর", "বিকাল", "বিকেল", "pm")),  # afternoon, not 4 am (step 9a)
    ),
    Question(10, "আবেদনকারীদের কি পূর্ণকালীন ছাত্র হতে হবে?", "BN → EN", "sample_clean.pdf", 1, ()),
]
NOT_IN_PDF = "Is there a swimming pool in the hostel?"  # question 11

live = pytest.mark.skipif(os.environ.get("ASKDOC_LIVE") != "1", reason="set ASKDOC_LIVE=1")


@pytest.fixture(scope="module")
def samples(
    tmp_path_factory: pytest.TempPathFactory, real_embedder: SentenceEmbedder
) -> sqlite3.Connection:
    """R1: a fresh database of the two sample PDFs; data/askdoc.db is never touched."""
    conn = connect(tmp_path_factory.mktemp("acceptance") / "askdoc.db")
    add_file(conn, ROOT / "samples" / "sample_clean.pdf", real_embedder)
    add_file(conn, ROOT / "samples" / "sample_long.pdf", real_embedder)
    return conn


@pytest.fixture
def ollama() -> OllamaLLM:
    llm = OllamaLLM()
    try:
        llm.check()
    except AskError as error:
        pytest.skip(str(error))
    return llm


@pytest.fixture
def scores(real_embedder: SentenceEmbedder) -> Callable[[sqlite3.Connection, str], str]:
    """The top pieces as 'file p1 0.62', for failure messages."""

    def top(conn: sqlite3.Connection, question: str) -> str:
        return ", ".join(
            f"{r.piece.source} p{r.piece.page} {r.score:.2f}"
            for r in top_pieces(conn, question, real_embedder)
        )

    return top


def bengali_letters(text: str) -> int:
    return sum("\u0980" <= ch <= "\u09ff" for ch in text)


def latin_letters(text: str) -> int:
    return sum(ch.isascii() and ch.isalpha() for ch in text)


# --- C1: search only -----------------------------------------------------------------------


@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: f"q{q.number}")
def test_c1_expected_page_is_kept_by_search(
    samples: sqlite3.Connection,
    real_embedder: SentenceEmbedder,
    scores: Callable[[sqlite3.Connection, str], str],
    q: Question,
) -> None:
    kept = [(r.piece.source, r.piece.page) for r in search(samples, q.text, real_embedder)]
    assert (q.source, q.page) in kept, (
        f"page not found: {q.source} p{q.page} not kept. Top: {scores(samples, q.text)}"
    )


# --- C2-C5: full pipeline with the LLM -------------------------------------------------------


@live
@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: f"q{q.number}")
def test_c2_c3_c4_answer_cites_page_with_fact_in_question_language(
    samples: sqlite3.Connection,
    real_embedder: SentenceEmbedder,
    ollama: OllamaLLM,
    scores: Callable[[sqlite3.Connection, str], str],
    q: Question,
) -> None:
    shown = main.ask(samples, q.text, real_embedder, ollama)
    assert shown != NOT_FOUND, f"not found. Top: {scores(samples, q.text)}"
    reply, sources = shown.split("\n\nSources:\n")
    assert f"{q.source}, page {q.page}" in sources, f"not cited: {shown}"
    plain = reply.translate(BENGALI_DIGITS).lower()
    for group in q.facts:
        assert any(word in plain for word in group), f"fact missing ({' or '.join(group)}): {reply}"
    if q.text.isascii():
        assert latin_letters(reply) > bengali_letters(reply), f"wrong language: {reply}"
    else:
        assert bengali_letters(reply) > 0, f"wrong language: {reply}"


@live
def test_c5_question_11_not_in_pdf(
    samples: sqlite3.Connection,
    real_embedder: SentenceEmbedder,
    ollama: OllamaLLM,
    scores: Callable[[sqlite3.Connection, str], str],
) -> None:
    shown = main.ask(samples, NOT_IN_PDF, real_embedder, ollama)
    assert shown == NOT_FOUND, f"Top: {scores(samples, NOT_IN_PDF)}"
