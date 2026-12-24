"""Step 11 tests: colored step log and error lines (askdoc/log.py).
Case and requirement ids (C2, R3, ...) refer to steps/11-color-log.md.

A real terminal can't be used in tests, so a StringIO that says it is one (Tty) stands in.
"""

import io
import logging
import re
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import FakeEmbedder

from askdoc import config, log, main
from askdoc.answer.ask import AskError
from askdoc.domain import Answer, Piece, Result

CYAN, YELLOW, RED, RESET = "\033[36m", "\033[33m", "\033[31m", "\033[0m"
CODE = re.compile(r"\033\[\d+m")
SRC = Path(__file__).resolve().parent.parent / "src" / "askdoc"

STEP_LINES = [
    "step 1  read sample_long.pdf: 2 pages",
    "step 5  question embedded with BAAI/bge-m3 (0.1 s)",
    "step 6  compared with 7 saved pieces: kept 2 of top 5 (best 0.71, threshold 0.40)",
    "step 7  skipped: no piece to answer from",
    "step 8  not found",
    "step 8  not found: no citation",
    "step 6  compared with 3 saved pieces: kept 0 of top 3 (best 0.30, threshold 0.40)",
]


class Tty(io.StringIO):
    """A stream that says it is a terminal."""

    def isatty(self) -> bool:
        return True


@pytest.fixture(autouse=True)
def reset_log(monkeypatch: pytest.MonkeyPatch) -> Any:
    """setup_log changes the askdoc logger; put it back after each test. NO_COLOR starts unset."""
    monkeypatch.delenv("NO_COLOR", raising=False)
    logger = logging.getLogger("askdoc")
    level, handlers, propagate = logger.level, logger.handlers[:], logger.propagate
    yield
    logger.setLevel(level)
    logger.handlers[:] = handlers
    logger.propagate = propagate


def terminal(monkeypatch: pytest.MonkeyPatch) -> Tty:
    """Make stderr a fake terminal. Called inside the test: pytest's output capture puts its
    own stderr back when the test starts, so a fixture doing this would be undone."""
    stream = Tty()
    monkeypatch.setattr(sys, "stderr", stream)
    return stream


# --- R1, C4, C5: when color is on -------------------------------------------------------------


def test_r1_c4_color_only_on_a_terminal() -> None:
    assert log.use_color(Tty(), {}) is True
    assert log.use_color(io.StringIO(), {}) is False  # a file, a pipe or a test


def test_c5_no_color_switches_it_off() -> None:
    assert log.use_color(Tty(), {"NO_COLOR": "1"}) is False
    assert log.use_color(Tty(), {"NO_COLOR": ""}) is True  # empty counts as not set


# --- C1, C2, R6: which part gets which color ---------------------------------------------------


def test_c1_step_label_cyan_rest_plain() -> None:
    line = "step 6  compared with 7 saved pieces: kept 2 of top 5 (best 0.71, threshold 0.40)"
    assert log.colorize(line) == f"{CYAN}step 6{RESET}" + line[len("step 6") :]


@pytest.mark.parametrize(
    "line",
    [
        "step 7  skipped: no piece to answer from",
        "step 8  not found",
        "step 8  not found: no citation",
        "step 6  compared with 3 saved pieces: kept 0 of top 3 (best 0.30, threshold 0.40)",
    ],
)
def test_c2_nothing_found_or_skipped_whole_line_yellow(line: str) -> None:
    assert log.colorize(line) == f"{YELLOW}{line}{RESET}"


def test_c2_kept_10_is_not_kept_0() -> None:
    line = "step 6  compared with 30 saved pieces: kept 10 of top 10 (best 0.80, threshold 0.40)"
    assert log.colorize(line).startswith(CYAN)


@pytest.mark.parametrize("line", [*STEP_LINES, "some other message"])
def test_r6_colors_only_wrap_the_text(line: str) -> None:
    assert CODE.sub("", log.colorize(line)) == line


def test_c3_error_label_red_rest_plain() -> None:
    assert (
        log.error_line("cannot reach Ollama", color=True)
        == f"{RED}error:{RESET} cannot reach Ollama"
    )
    assert log.error_line("cannot reach Ollama", color=False) == "error: cannot reach Ollama"


# --- R1, C4, C6: wired into the commands' logger -----------------------------------------------


def test_r1_step_lines_colored_on_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    tty = terminal(monkeypatch)
    log.setup_log(quiet=False)
    logging.getLogger("askdoc.store.search").info("step 1  read x.pdf: 1 page")
    assert tty.getvalue() == f"{CYAN}step 1{RESET}  read x.pdf: 1 page\n"


def test_c5_no_color_on_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    tty = terminal(monkeypatch)
    monkeypatch.setenv("NO_COLOR", "1")
    log.setup_log(quiet=False)
    logging.getLogger("askdoc").info("step 1  read x.pdf: 1 page")
    assert tty.getvalue() == "step 1  read x.pdf: 1 page\n"


def test_c4_r5_captured_output_has_no_codes(capsys: pytest.CaptureFixture[str]) -> None:
    log.setup_log(quiet=False)
    logging.getLogger("askdoc").info("step 7  skipped: no piece to answer from")
    log.show_error("cannot reach Ollama")
    assert capsys.readouterr().err == (
        "step 7  skipped: no piece to answer from\nerror: cannot reach Ollama\n"
    )


def test_c3_c6_quiet_hides_steps_but_errors_still_red(monkeypatch: pytest.MonkeyPatch) -> None:
    tty = terminal(monkeypatch)
    log.setup_log(quiet=True)
    logging.getLogger("askdoc").info("step 1  hidden")
    log.show_error("cannot reach Ollama")
    assert tty.getvalue() == f"{RED}error:{RESET} cannot reach Ollama\n"


# --- R3: every command's error goes through the helper -----------------------------------------


def test_r3_no_command_prints_its_own_error_line() -> None:
    printing = [
        path.relative_to(SRC).as_posix()
        for path in SRC.rglob("*.py")
        if 'print(f"error:' in path.read_text(encoding="utf-8")
    ]
    assert printing == []


# --- C3, C7: a whole command -------------------------------------------------------------------

PAYMENT = Result(0.77, Piece("sample_clean.pdf", 1, 2, "Payment", "৫,০০০ টাকা মাসে।"))


class FakeLLM:
    name = config.OLLAMA_MODEL

    def __init__(self, down: bool = False) -> None:
        self.down = down

    def check(self) -> None:
        if self.down:
            raise AskError("cannot reach Ollama at http://localhost:11434")

    def complete(self, system: str, prompt: str) -> str:
        raise AssertionError("answer() is replaced")


def test_c3_command_error_red_on_a_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    tty = terminal(monkeypatch)
    assert main.main(["How much?"], llm=FakeLLM(down=True), embedder=FakeEmbedder()) == 1
    assert tty.getvalue().endswith(
        f"{RED}error:{RESET} cannot reach Ollama at http://localhost:11434\n"
    )


def test_c7_answer_and_sources_stay_plain(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    tty = terminal(monkeypatch)
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))
    monkeypatch.setattr(main, "search", lambda conn, q, embedder: [PAYMENT])
    monkeypatch.setattr(main, "answer", lambda q, r, llm: Answer(True, "৫,০০০ টাকা [1]", (1,)))
    assert main.main(["How much?"], llm=FakeLLM(), embedder=FakeEmbedder()) == 0
    out = capsys.readouterr().out
    assert out.startswith("৫,০০০ টাকা [1]") and "Sources:" in out
    assert "\033[" not in out
    assert f"{CYAN}step 8{RESET}" in tty.getvalue()  # the step log on the terminal is colored
