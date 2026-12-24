"""Step 12 tests: token counts and the raw LLM reply in the step log.
Case and requirement ids (C2, R3, ...) refer to steps/12-llm-debug.md.
No model loads: Ollama, search and the embedding model are replaced by fakes.
"""

import io
import json
import logging
import re
from pathlib import Path
from typing import Any

import pytest
from conftest import FakeEmbedder

from askdoc import config, domain, log, main
from askdoc.answer import ask
from askdoc.answer.ask import AskError, OllamaLLM, answer
from askdoc.domain import Piece, Reply, Result

PAYMENT = Result(0.77, Piece("sample_clean.pdf", 1, 2, "Payment", "৫,০০০ টাকা মাসে।"))
RENEWAL = Result(0.60, Piece("sample_clean.pdf", 3, 3, "Renewal", "CGPA 3.50."))
FOUND = json.dumps({"found": True, "answer": "৫,০০০ টাকা [1]", "cited": [1]}, ensure_ascii=False)
NOT_FOUND = json.dumps({"found": False, "answer": "", "cited": []})
MODEL = re.escape(config.OLLAMA_MODEL)


class FakeLLM:
    name = config.OLLAMA_MODEL

    def __init__(self, raw: str = FOUND, tokens_in: int | None = 812, tokens_out: int | None = 46):
        self.reply = Reply(raw, tokens_in, tokens_out)
        self.calls = 0

    def check(self) -> None:
        pass

    def complete(self, system: str, prompt: str) -> Reply:
        self.calls += 1
        return self.reply


@pytest.fixture(autouse=True)
def reset_log(monkeypatch: pytest.MonkeyPatch) -> Any:
    """setup_log changes the askdoc logger; put it back after each test. NO_COLOR keeps it plain."""
    monkeypatch.setenv("NO_COLOR", "1")
    logger = logging.getLogger("askdoc")
    level, handlers, propagate = logger.level, logger.handlers[:], logger.propagate
    yield
    logger.setLevel(level)
    logger.handlers[:] = handlers
    logger.propagate = propagate


def records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name.startswith("askdoc")]


def raw_lines(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in records(caplog) if "raw reply" in r.getMessage()]


# --- R1, R5, C7: counts come from the LLM's reply ----------------------------------------------


def test_r5_reply_type_in_domain() -> None:
    assert domain.Reply is Reply
    assert Reply("x", 1, 2) == Reply(text="x", input_tokens=1, output_tokens=2)


def use_chat(monkeypatch: pytest.MonkeyPatch, body: dict[str, Any]) -> None:
    data = json.dumps(body).encode()
    monkeypatch.setattr(ask, "urlopen", lambda request, timeout: io.BytesIO(data))


def test_r1_ollama_counts_read_from_its_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    use_chat(
        monkeypatch,
        {"message": {"content": FOUND}, "prompt_eval_count": 812, "eval_count": 46, "done": True},
    )
    assert OllamaLLM().complete("RULES", "PROMPT") == Reply(FOUND, 812, 46)


def test_c7_ollama_without_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    use_chat(monkeypatch, {"message": {"content": FOUND}, "done": True})
    assert OllamaLLM().complete("RULES", "PROMPT") == Reply(FOUND, None, None)


# --- R2, C1, C5, C7: the step 7 line -----------------------------------------------------------


def test_c1_r2_step_7_line_shows_tokens(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="askdoc")
    answer("How much?", [PAYMENT, RENEWAL], FakeLLM())
    [line] = [r.getMessage() for r in records(caplog)]
    assert re.fullmatch(
        rf"step 7  {MODEL} answered from 2 pieces \(\d+\.\d s, 812 tokens in, 46 out\)", line
    )


def test_c7_missing_counts_shown_as_question_mark(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="askdoc")
    answer("How much?", [PAYMENT], FakeLLM(tokens_in=None, tokens_out=None))
    [line] = [r.getMessage() for r in records(caplog)]
    assert line.endswith(" s, ? tokens in, ? out)")


def test_c5_no_pieces_no_tokens_no_raw_reply(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="askdoc")
    llm = FakeLLM()
    answer("Swimming pool?", [], llm)
    assert llm.calls == 0
    assert [r.getMessage() for r in records(caplog)] == ["step 7  skipped: no piece to answer from"]


# --- R3, C2, C3, C4, C6, C8: the raw reply line ------------------------------------------------


def test_c2_r3_raw_reply_is_a_debug_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="askdoc")
    answer("How much?", [PAYMENT], FakeLLM())
    got = records(caplog)
    assert [r.getMessage() for r in got][1] == f"step 7  raw reply: {FOUND}"
    assert got[1].levelno == logging.DEBUG


def test_c3_no_raw_reply_without_debug(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger="askdoc")
    answer("How much?", [PAYMENT], FakeLLM())
    assert raw_lines(caplog) == []


def test_c4_not_found_reply_still_shown(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="askdoc")
    assert answer("Swimming pool?", [PAYMENT], FakeLLM(NOT_FOUND)).found is False
    assert raw_lines(caplog) == [f"step 7  raw reply: {NOT_FOUND}"]


@pytest.mark.parametrize(
    "raw",
    [
        "not json at all",
        json.dumps({"found": True, "answer": "x [9]", "cited": [9]}),  # cites a piece not sent
    ],
)
def test_c6_broken_reply_shown_exactly(caplog: pytest.LogCaptureFixture, raw: str) -> None:
    """A broken reply stops with an error (since step 7); the raw line is logged before it."""
    caplog.set_level(logging.DEBUG, logger="askdoc")
    with pytest.raises(AskError, match="expected shape"):
        answer("How much?", [PAYMENT], FakeLLM(raw))
    assert raw_lines(caplog) == [f"step 7  raw reply: {raw}"]


def test_c8_multi_line_reply_on_one_line(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="askdoc")
    raw = '{\n  "found": false,\n  "answer": "",\n  "cited": []\n}'
    answer("How much?", [PAYMENT], FakeLLM(raw))
    assert raw_lines(caplog) == [
        'step 7  raw reply: {\\n  "found": false,\\n  "answer": "",\\n  "cited": []\\n}'
    ]


# --- C9, R6: showing the debug line ------------------------------------------------------------


def test_c2_debug_shows_debug_lines(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=False, debug=True)
    logging.getLogger("askdoc").debug("step 7  raw reply: {}")
    assert capsys.readouterr().err == "step 7  raw reply: {}\n"


def test_c3_debug_off_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=False)
    logging.getLogger("askdoc").debug("step 7  raw reply: {}")
    assert capsys.readouterr().err == ""


def test_c9_quiet_wins_over_debug(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=True, debug=True)
    logging.getLogger("askdoc").debug("step 7  raw reply: {}")
    logging.getLogger("askdoc").info("step 7  answered")
    assert capsys.readouterr().err == ""


def test_r6_raw_line_gets_the_cyan_label() -> None:
    assert log.colorize(f"step 7  raw reply: {FOUND}").startswith(f"{log.CYAN}step 7{log.RESET}")


# --- C10, R4: the commands ---------------------------------------------------------------------


def run_main(
    argv: list[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: Any
) -> tuple[str, str]:
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))
    monkeypatch.setattr(main, "search", lambda conn, q, embedder: [PAYMENT])
    assert main.main(argv, llm=FakeLLM(), embedder=FakeEmbedder()) == 0
    captured = capsys.readouterr()
    return captured.out, captured.err


def test_c10_r4_main_debug_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out, err = run_main(["How much?"], monkeypatch, tmp_path, capsys)
    assert "812 tokens in, 46 out" in err
    assert "raw reply" not in err

    debug_out, debug_err = run_main(["--debug", "How much?"], monkeypatch, tmp_path, capsys)
    assert f"step 7  raw reply: {FOUND}\n" in debug_err
    assert debug_out == out  # the formatted answer doesn't change
    assert out.startswith("৫,০০০ টাকা [1]") and "Sources:" in out


def test_c9_main_quiet_and_debug(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out, err = run_main(["--debug", "-q", "How much?"], monkeypatch, tmp_path, capsys)
    assert err == ""
    assert out.startswith("৫,০০০ টাকা [1]")


def test_c10_ask_command_debug_flag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))
    monkeypatch.setattr(ask, "OllamaLLM", FakeLLM)
    monkeypatch.setattr(ask, "SentenceEmbedder", FakeEmbedder)
    monkeypatch.setattr(ask, "search", lambda conn, q, embedder: [PAYMENT])
    assert ask.main(["--debug", "How much?"]) == 0
    captured = capsys.readouterr()
    assert f"step 7  raw reply: {FOUND}\n" in captured.err
    assert "812 tokens in, 46 out" in captured.err
    assert captured.out.startswith("found: yes")
