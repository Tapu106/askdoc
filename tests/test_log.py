"""Step 8a tests: the step-by-step log.
Case and requirement ids (C1, R3, ...) refer to steps/08a-log.md.
No model loads: embedding, the LLM and Ollama are replaced by fakes (passed in since step 10).
"""

import io
import json
import logging
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from conftest import FakeEmbedder

from askdoc import add, config, log, main
from askdoc.add import add_file
from askdoc.answer import ask
from askdoc.answer.ask import Answer, OllamaLLM, answer
from askdoc.answer.show import format_answer
from askdoc.domain import Reply
from askdoc.ingest.chunk import Piece
from askdoc.store import db, search
from askdoc.store.db import connect
from askdoc.store.search import Result

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
LONG = SAMPLES / "sample_long.pdf"  # 4 pieces
SECONDS = r"\(\d+\.\d s"
TOKENS = r", 812 tokens in, 46 out\)"  # the fake LLM's counts (step 12)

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


class FakeLLM:
    """Replies with a fixed answer; check() writes one step line like the real one."""

    name = config.OLLAMA_MODEL

    def __init__(self, raw: str = "") -> None:
        self.raw = raw

    def check(self) -> None:
        logging.getLogger("askdoc").info("step 7  x")

    def complete(self, system: str, prompt: str) -> Reply:
        return Reply(self.raw, 812, 46)


# --- adding a file -------------------------------------------------------------------------


def test_c1_r1_r3_add_file_logs_steps_1_to_4(
    steps: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    add_file(connect(tmp_path / "askdoc.db"), LONG, FakeEmbedder())
    got = lines(steps)
    assert len(got) == 4
    assert re.fullmatch(r"step 1  read sample_long\.pdf: \d+ pages?", got[0])
    assert got[1] == "step 2  cut into 4 pieces"
    assert re.fullmatch(rf"step 3  embedded 4 pieces with BAAI/bge-m3 {SECONDS}\)", got[2])
    assert got[3] == "step 4  saved 4 pieces to askdoc.db"


def test_c7_unchanged_file_logs_only_step_1(
    steps: pytest.LogCaptureFixture, tmp_path: Path
) -> None:
    conn = connect(tmp_path / "askdoc.db")
    add_file(conn, LONG, FakeEmbedder())
    steps.clear()
    add_file(conn, LONG, FakeEmbedder())
    got = lines(steps)
    assert len(got) == 1 and got[0].startswith("step 1  read sample_long.pdf")


# --- asking: steps 5 and 6 -----------------------------------------------------------------


@pytest.fixture
def saved(monkeypatch: pytest.MonkeyPatch) -> FakeEmbedder:
    """Three saved pieces with fixed vectors; the question matches the first one best."""
    pieces = [PAYMENT.piece, RENEWAL.piece, Piece("x.pdf", 1, 1, "", "Other.")]
    vectors = np.eye(3, 4, dtype=np.float32)
    monkeypatch.setattr(search, "load_pieces", lambda conn: (pieces, vectors, config.EMBED_MODEL))
    question = np.array([[0.9, 0.3, 0.1, 0.3]], dtype=np.float32)
    return FakeEmbedder(lambda texts: question)


def test_c1_r1_search_logs_steps_5_and_6(
    steps: pytest.LogCaptureFixture, saved: FakeEmbedder
) -> None:
    search.search(None, "How much?", saved)  # type: ignore[arg-type]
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
    steps: pytest.LogCaptureFixture, saved: FakeEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "SEARCH_THRESHOLD", 0.95)
    assert search.search(None, "Swimming pool?", saved) == []  # type: ignore[arg-type]
    assert lines(steps)[1].startswith("step 6  compared with 3 saved pieces: kept 0 of top 3")
    assert lines(steps)[1].endswith("(best 0.90, threshold 0.95)")


# --- asking: step 7 ------------------------------------------------------------------------


def test_c1_ollama_check_logged(
    steps: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    tags = json.dumps({"models": [{"name": config.OLLAMA_MODEL}]}).encode()
    monkeypatch.setattr(ask, "urlopen", lambda request, timeout: io.BytesIO(tags))
    OllamaLLM().check()
    assert lines(steps) == [f"step 7  Ollama ready: {config.OLLAMA_MODEL}"]


def test_c1_r3_llm_answer_logged_with_seconds(steps: pytest.LogCaptureFixture) -> None:
    llm = FakeLLM(json.dumps({"found": True, "answer": "x [1]", "cited": [1]}))
    answer("q", [PAYMENT, RENEWAL], llm)
    answer("q", [PAYMENT], llm)
    got = lines(steps)
    assert re.fullmatch(
        rf"step 7  {re.escape(config.OLLAMA_MODEL)} answered from 2 pieces {SECONDS}{TOKENS}",
        got[0],
    )
    assert re.fullmatch(
        rf"step 7  {re.escape(config.OLLAMA_MODEL)} answered from 1 piece {SECONDS}{TOKENS}",
        got[1],
    )


def test_c2_no_pieces_llm_skipped(steps: pytest.LogCaptureFixture) -> None:
    answer("Swimming pool?", [], FakeLLM())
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
    monkeypatch.setattr(main, "search", lambda conn, q, embedder: [PAYMENT])
    monkeypatch.setattr(main, "answer", lambda q, r, llm: Answer(True, "a [1]", (1,)))
    fakes = {"llm": FakeLLM(), "embedder": FakeEmbedder()}

    assert main.main(["How much?"], **fakes) == 0
    loud = capsys.readouterr()
    assert "step 7  x" in loud.err and "step 8  1 source" in loud.err
    assert "step" not in loud.out

    for flag in ("-q", "--quiet"):
        assert main.main([flag, "How much?"], **fakes) == 0
        quiet = capsys.readouterr()
        assert quiet.err == ""
        assert quiet.out.startswith("a [1]")

    assert main.main(["-q", "one", "two"], **fakes) == 2


def test_c8_add_quiet_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))

    assert add.main([str(LONG)], embedder=FakeEmbedder()) == 0
    loud = capsys.readouterr()
    assert loud.err.startswith("step 1  read sample_long.pdf")
    assert "step 4  saved 4 pieces" in loud.err
    assert loud.out == f"sample_long.pdf: saved 4 pieces to {config.DB_PATH}\n"

    assert db.main(["remove", "sample_long.pdf"]) == 0
    capsys.readouterr()
    assert add.main([str(LONG), "--quiet"], embedder=FakeEmbedder()) == 0
    quiet = capsys.readouterr()
    assert quiet.err == ""
    assert quiet.out == f"sample_long.pdf: saved 4 pieces to {config.DB_PATH}\n"
