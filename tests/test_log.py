"""Step 8a tests: the step-by-step log.
Case and requirement ids (C1, R3, ...) refer to steps/08a-log.md.
No model loads: embedding, the LLM and Ollama are replaced by fakes.
"""

import io
import json
import logging
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from askdoc import config, log, main
from askdoc.answer import ask
from askdoc.answer.ask import Answer, answer, check_ollama
from askdoc.answer.show import format_answer
from askdoc.ingest.chunk import Piece
from askdoc.store import db, search
from askdoc.store.db import add_file, connect
from askdoc.store.search import Result

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
LONG = SAMPLES / "sample_long.pdf"  # 4 pieces
SECONDS = r"\(\d+\.\d s"

PAYMENT = Result(0.77, Piece("sample_clean.pdf", 1, 2, "Payment", "৫,০০০ টাকা মাসে।"))
RENEWAL = Result(0.60, Piece("sample_clean.pdf", 3, 3, "Renewal", "CGPA 3.50."))


@pytest.fixture(autouse=True)
def reset_log() -> Any:
    """setup_log changes the askdoc logger; put it back after each test."""
    logger = logging.getLogger("askdoc")
    level, handlers, propagate = logger.level, logger.handlers[:], logger.propagate
    yield
    logger.setLevel(level)
    logger.handlers[:] = handlers
    logger.propagate = propagate


@pytest.fixture
def steps(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO, logger="askdoc")
    return caplog


def lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name.startswith("askdoc")]


def fake_embed(pieces: list[Piece]) -> np.ndarray:
    return np.ones((len(pieces), 1024), dtype=np.float32) / 32  # length 1


# --- adding a file -------------------------------------------------------------------------


def test_c1_r1_r3_add_file_logs_steps_1_to_4(
    steps: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(db, "embed_pieces", fake_embed)
    add_file(connect(tmp_path / "askdoc.db"), LONG)
    got = lines(steps)
    assert len(got) == 4
    assert re.fullmatch(r"step 1  read sample_long\.pdf: \d+ pages?", got[0])
    assert got[1] == "step 2  cut into 4 pieces"
    assert re.fullmatch(rf"step 3  embedded 4 pieces with BAAI/bge-m3 {SECONDS}\)", got[2])
    assert got[3] == "step 4  saved 4 pieces to askdoc.db"


def test_c7_unchanged_file_logs_only_step_1(
    steps: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(db, "embed_pieces", fake_embed)
    conn = connect(tmp_path / "askdoc.db")
    add_file(conn, LONG)
    steps.clear()
    add_file(conn, LONG)
    got = lines(steps)
    assert len(got) == 1 and got[0].startswith("step 1  read sample_long.pdf")


# --- asking: steps 5 and 6 -----------------------------------------------------------------


@pytest.fixture
def saved(monkeypatch: pytest.MonkeyPatch) -> None:
    """Three saved pieces with fixed vectors; the question matches the first one best."""
    pieces = [PAYMENT.piece, RENEWAL.piece, Piece("x.pdf", 1, 1, "", "Other.")]
    vectors = np.eye(3, 4, dtype=np.float32)
    monkeypatch.setattr(search, "load_pieces", lambda conn: (pieces, vectors, config.EMBED_MODEL))
    question = np.array([0.9, 0.3, 0.1, 0.3], dtype=np.float32)
    monkeypatch.setattr(search, "embed_question", lambda q: question)


def test_c1_r1_search_logs_steps_5_and_6(steps: pytest.LogCaptureFixture, saved: None) -> None:
    search.search(None, "How much?")  # type: ignore[arg-type]
    got = lines(steps)
    assert len(got) == 2
    assert re.match(rf"step 5  question embedded with BAAI/bge-m3 {SECONDS}", got[0])
    threshold = config.SEARCH_THRESHOLD
    kept = sum(score >= threshold for score in (0.9, 0.3, 0.1))  # the fake scores
    assert got[1] == (
        f"step 6  compared with 3 saved pieces: kept {kept} of top 3 "
        f"(best 0.90, threshold {threshold:.2f})"
    )


def test_c2_nothing_kept_shows_best_score(
    steps: pytest.LogCaptureFixture, saved: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "SEARCH_THRESHOLD", 0.95)
    assert search.search(None, "Swimming pool?") == []  # type: ignore[arg-type]
    assert lines(steps)[1].startswith("step 6  compared with 3 saved pieces: kept 0 of top 3")
    assert lines(steps)[1].endswith("(best 0.90, threshold 0.95)")


# --- asking: step 7 ------------------------------------------------------------------------


def test_c1_ollama_check_logged(
    steps: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    tags = json.dumps({"models": [{"name": config.OLLAMA_MODEL}]}).encode()
    monkeypatch.setattr(ask, "urlopen", lambda request, timeout: io.BytesIO(tags))
    check_ollama()
    assert lines(steps) == [f"step 7  Ollama ready: {config.OLLAMA_MODEL}"]


def test_c1_r3_llm_answer_logged_with_seconds(
    steps: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    reply = json.dumps({"found": True, "answer": "x [1]", "cited": [1]})
    monkeypatch.setattr(ask, "call_llm", lambda system, prompt: reply)
    answer("q", [PAYMENT, RENEWAL])
    answer("q", [PAYMENT])
    got = lines(steps)
    assert re.fullmatch(
        rf"step 7  {re.escape(config.OLLAMA_MODEL)} answered from 2 pieces {SECONDS}\)", got[0]
    )
    assert re.fullmatch(
        rf"step 7  {re.escape(config.OLLAMA_MODEL)} answered from 1 piece {SECONDS}\)", got[1]
    )


def test_c2_no_pieces_llm_skipped(steps: pytest.LogCaptureFixture) -> None:
    answer("Swimming pool?", [])
    assert lines(steps) == ["step 7  skipped: no piece to answer from"]


# --- asking: step 8 ------------------------------------------------------------------------


def test_c1_sources_counted(steps: pytest.LogCaptureFixture) -> None:
    format_answer(Answer(True, "a [1], b [2].", (1, 2)), [PAYMENT, RENEWAL])
    assert lines(steps) == ["step 8  2 sources"]


def test_c4_removed_citation_counted(steps: pytest.LogCaptureFixture) -> None:
    format_answer(Answer(True, "a [1], b [7].", (1,)), [PAYMENT, RENEWAL])
    assert lines(steps) == ["step 8  1 source, removed 1 citation"]


def test_c3_llm_not_found(steps: pytest.LogCaptureFixture) -> None:
    format_answer(Answer(False, "", ()), [PAYMENT])
    format_answer(Answer(True, "no citation", ()), [PAYMENT])
    assert lines(steps) == ["step 8  not found", "step 8  not found: no citation"]


def test_c2_nothing_kept_no_step_8_line(steps: pytest.LogCaptureFixture) -> None:
    format_answer(Answer(False, "", ()), [])
    assert lines(steps) == []


# --- showing the lines ---------------------------------------------------------------------


def test_r2_r4_lines_go_to_stderr_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=False)
    logging.getLogger("askdoc.store.search").info("step 6  hello")
    captured = capsys.readouterr()
    assert captured.err == "step 6  hello\n"
    assert captured.out == ""


def test_c8_quiet_shows_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=True)
    logging.getLogger("askdoc.store.search").info("step 6  hello")
    assert capsys.readouterr().err == ""


def test_setup_twice_prints_once(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=False)
    log.setup_log(quiet=False)  # the loop or tests may call it again
    logging.getLogger("askdoc").info("step 1  once")
    assert capsys.readouterr().err == "step 1  once\n"


def test_d3_model_library_noise_hidden() -> None:
    import transformers

    log.setup_log(quiet=False)
    assert transformers.logging.get_verbosity() == logging.ERROR
    assert not transformers.utils.logging.is_progress_bar_enabled()
    assert logging.getLogger("huggingface_hub").getEffectiveLevel() >= logging.ERROR


# --- commands ------------------------------------------------------------------------------


def test_c8_main_quiet_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))
    monkeypatch.setattr(main, "check_ollama", lambda: logging.getLogger("askdoc").info("step 7  x"))
    monkeypatch.setattr(main, "search", lambda conn, q: [PAYMENT])
    monkeypatch.setattr(main, "answer", lambda q, r: Answer(True, "a [1]", (1,)))

    assert main.main(["How much?"]) == 0
    loud = capsys.readouterr()
    assert "step 7  x" in loud.err and "step 8  1 source" in loud.err
    assert "step" not in loud.out

    for flag in ("-q", "--quiet"):
        assert main.main([flag, "How much?"]) == 0
        quiet = capsys.readouterr()
        assert quiet.err == ""
        assert quiet.out.startswith("a [1]")

    assert main.main(["-q", "one", "two"]) == 2


def test_c8_db_add_quiet_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))
    monkeypatch.setattr(db, "embed_pieces", fake_embed)

    assert db.main(["add", str(LONG)]) == 0
    loud = capsys.readouterr()
    assert loud.err.startswith("step 1  read sample_long.pdf")
    assert "step 4  saved 4 pieces" in loud.err
    assert loud.out == f"sample_long.pdf: saved 4 pieces to {config.DB_PATH}\n"

    assert db.main(["remove", "sample_long.pdf"]) == 0
    capsys.readouterr()
    assert db.main(["add", str(LONG), "--quiet"]) == 0
    quiet = capsys.readouterr()
    assert quiet.err == ""
    assert quiet.out == f"sample_long.pdf: saved 4 pieces to {config.DB_PATH}\n"
