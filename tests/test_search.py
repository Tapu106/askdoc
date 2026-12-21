"""Step 6 tests: askdoc/store/search.py.
Case and requirement ids (C1, R3, ...) refer to steps/06-search.md.

Fake tests save hand-made 4-number vectors, so every score is known in advance.
Tests marked "real model" use BAAI/bge-m3 from the cache.
"""

import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from askdoc import config
from askdoc.ingest.chunk import Piece
from askdoc.store import db, search
from askdoc.store.db import add_file, connect
from askdoc.store.search import Result, SearchError, top_pieces
from askdoc.store.search import search as find

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "samples" / "sample_clean.pdf"  # Eligibility, Payment, Renewal
LONG = ROOT / "samples" / "sample_long.pdf"  # 3 x Hostel Rules, Library


def unit(*numbers: float) -> np.ndarray:
    vector = np.array(numbers, dtype=np.float32)
    return vector / np.linalg.norm(vector)


# Saved vectors for sample_clean: one direction per piece.
CLEAN_VECTORS = np.stack([unit(1, 0, 0, 0), unit(0, 1, 0, 0), unit(0, 0, 1, 0)])


@pytest.fixture
def conn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> sqlite3.Connection:
    """A database holding sample_clean with CLEAN_VECTORS."""
    monkeypatch.setattr(db, "embed_pieces", lambda pieces: CLEAN_VECTORS[: len(pieces)])
    conn = connect(tmp_path / "askdoc.db")
    add_file(conn, CLEAN)
    return conn


def ask(monkeypatch: pytest.MonkeyPatch, vector: np.ndarray) -> list[str]:
    """Make every question embed to this vector. Returns the questions it was given."""
    asked: list[str] = []

    def fake(question: str) -> np.ndarray:
        asked.append(question)
        return vector

    monkeypatch.setattr(search, "embed_question", fake)
    return asked


def headings(results: list[Result]) -> list[str]:
    return [result.piece.heading for result in results]


# --- settings ------------------------------------------------------------------------------


def test_r1_r3_settings_in_config() -> None:
    assert config.SEARCH_TOP_K == 5
    assert 0 < config.SEARCH_THRESHOLD < 1  # the value itself is set only in config.py


# --- fake vectors --------------------------------------------------------------------------


def test_r1_r2_best_first_with_score_and_piece(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask(monkeypatch, unit(0.3, 0.9, 0.6, 0))  # Payment > Renewal > Eligibility
    results = top_pieces(conn, "How much?")
    assert headings(results) == ["Payment", "Renewal", "Eligibility"]
    scores = [result.score for result in results]
    assert scores == sorted(scores, reverse=True)
    assert scores[0] == pytest.approx(0.9 / np.linalg.norm([0.3, 0.9, 0.6]), abs=1e-6)
    best = results[0].piece
    assert isinstance(best, Piece)
    assert (best.source, best.page, best.number) == ("sample_clean.pdf", 1, 2)
    assert best.text.startswith("বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।")


def test_r1_at_most_top_k(conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "SEARCH_TOP_K", 2)
    ask(monkeypatch, unit(0.3, 0.9, 0.6, 0))
    assert headings(top_pieces(conn, "How much?")) == ["Payment", "Renewal"]


def test_r3_pieces_below_threshold_left_out(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "SEARCH_THRESHOLD", 0.55)  # fake scores are picked around 0.55
    ask(monkeypatch, unit(0.3, 0.9, 0.6, 0))  # scores 0.27, 0.80, 0.53
    assert headings(find(conn, "How much?")) == ["Payment"]
    monkeypatch.setattr(config, "SEARCH_THRESHOLD", 0.5)
    assert headings(find(conn, "How much?")) == ["Payment", "Renewal"]


def test_r3_score_equal_to_threshold_is_kept(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask(monkeypatch, CLEAN_VECTORS[1])  # Payment scores exactly 1.0
    monkeypatch.setattr(config, "SEARCH_THRESHOLD", 1.0)
    assert headings(find(conn, "How much?")) == ["Payment"]


def test_c3_nothing_relevant_gives_empty_result(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask(monkeypatch, unit(0, 0, 0, 1))  # all scores 0
    assert find(conn, "What is the capital of France?") == []
    assert len(top_pieces(conn, "What is the capital of France?")) == 3


def test_c4_fewer_pieces_than_top_k(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask(monkeypatch, unit(1, 1, 1, 0))
    assert len(top_pieces(conn, "anything")) == 3


def test_r4_equal_scores_keep_reading_order(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask(monkeypatch, unit(1, 0, 1, 0))  # Eligibility and Renewal tie
    assert headings(top_pieces(conn, "q")) == ["Eligibility", "Renewal", "Payment"]
    assert headings(top_pieces(conn, "q")) == ["Eligibility", "Renewal", "Payment"]


def test_c5_several_files_searched_together(
    conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    long_vectors = np.stack([unit(0, 0, 0, 1)] * 4)
    monkeypatch.setattr(db, "embed_pieces", lambda pieces: long_vectors)
    add_file(conn, LONG)
    ask(monkeypatch, unit(0, 0.6, 0, 0.8))  # long pieces 0.8, Payment 0.6
    results = top_pieces(conn, "q")
    assert len(results) == 5
    assert [r.piece.source for r in results] == ["sample_long.pdf"] * 4 + ["sample_clean.pdf"]
    assert [r.piece.number for r in results[:4]] == [1, 2, 3, 4]


def test_c6_no_files_saved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = ask(monkeypatch, unit(1, 0, 0, 0))
    with pytest.raises(SearchError, match="no files saved, add a PDF first"):
        find(connect(tmp_path / "empty.db"), "How much?")
    assert asked == []


def test_c7_other_model_refused(conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    asked = ask(monkeypatch, unit(1, 0, 0, 0))
    monkeypatch.setattr(config, "EMBED_MODEL", "intfloat/multilingual-e5-small")
    with pytest.raises(SearchError, match="re-embed"):
        find(conn, "How much?")
    assert asked == []


def test_c8_bad_question_raises_step5_error(conn: sqlite3.Connection) -> None:
    """Real embed_question: it fails before loading the model."""
    with pytest.raises(ValueError, match="empty question"):
        find(conn, "   ")


# --- real model ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def real_conn(tmp_path_factory: pytest.TempPathFactory) -> sqlite3.Connection:
    conn = connect(tmp_path_factory.mktemp("real") / "askdoc.db")
    add_file(conn, CLEAN)
    add_file(conn, LONG)
    return conn


@pytest.mark.parametrize(
    ("question", "source", "heading"),
    [
        ("বৃত্তি কত টাকা মাসে?", "sample_clean.pdf", "Payment"),
        ("How much is the scholarship per month?", "sample_clean.pdf", "Payment"),
        ("What CGPA do I need?", "sample_clean.pdf", "Eligibility"),
        ("When must students return to the hostel?", "sample_long.pdf", "Hostel Rules"),
        ("লাইব্রেরি কখন খোলে?", "sample_long.pdf", "Library"),
        ("Can guests stay overnight?", "sample_long.pdf", "Hostel Rules"),
    ],
)
def test_c1_c2_real_question_finds_its_piece(
    real_conn: sqlite3.Connection, question: str, source: str, heading: str
) -> None:
    results = find(real_conn, question)
    assert results, "nothing passed the threshold"
    assert (results[0].piece.source, results[0].piece.heading) == (source, heading)


# "Is there a swimming pool?" (best 0.46) left out since the threshold went to 0.40 on
# 2026-12-21: close-topic questions now pass search and the LLM says not found (step 7).
@pytest.mark.parametrize("question", ["What is the capital of France?", "How do I bake a cake?"])
def test_c3_real_question_not_in_pdf_finds_nothing(
    real_conn: sqlite3.Connection, question: str
) -> None:
    assert find(real_conn, question) == []


# --- command (real model) ------------------------------------------------------------------


def run(module: str, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env={**os.environ, "HF_HUB_OFFLINE": "1"},
    )


def test_r6_command_shows_top_pieces_and_verdict(tmp_path: Path) -> None:
    assert run("askdoc.store.db", "add", str(CLEAN), cwd=tmp_path).returncode == 0

    found = run("askdoc.store.search", "বৃত্তি কত টাকা মাসে?", cwd=tmp_path)
    assert found.returncode == 0, found.stderr
    lines = found.stdout.splitlines()
    assert len(lines) == 4  # 3 pieces + verdict
    assert re.match(r"0\.\d\d  pass   sample_clean\.pdf  page 1  Payment ", lines[0])
    threshold = re.escape(f"{config.SEARCH_THRESHOLD:.2f}")
    assert re.fullmatch(rf"kept [1-3] of 3 pieces \(threshold {threshold}\)", lines[-1])

    missing = run("askdoc.store.search", "What is the capital of France?", cwd=tmp_path)
    lines = missing.stdout.splitlines()
    assert all(" below  " in line for line in lines[:-1])
    assert lines[-1] == "Not found in the document"


def test_r6_command_errors(tmp_path: Path) -> None:
    usage = run("askdoc.store.search", cwd=tmp_path)
    assert usage.returncode == 2
    assert usage.stderr.startswith('usage: python -m askdoc.store.search "<question>"')

    empty_db = run("askdoc.store.search", "How much?", cwd=tmp_path)
    assert empty_db.returncode == 1
    assert empty_db.stderr == "error: no files saved, add a PDF first\n"
