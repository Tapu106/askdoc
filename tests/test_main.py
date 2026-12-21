"""Step 8 tests: askdoc/main.py (the day-to-day command).
Case and requirement ids (C8, R6, ...) refer to steps/08-show.md.
Ollama, search and the LLM are replaced by fakes: no model loads.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from askdoc import config, main
from askdoc.answer.ask import Answer, AskError
from askdoc.answer.show import format_answer
from askdoc.ingest.chunk import Piece
from askdoc.store.search import NOT_FOUND, Result, SearchError

PAYMENT = Result(0.77, Piece("sample_clean.pdf", 1, 2, "Payment", "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।"))
FOUND = Answer(True, "৫,০০০ টাকা [1]", (1,))


class Fakes:
    """Records calls to the replaced Ollama check, search and LLM."""

    def __init__(self) -> None:
        self.checks = 0
        self.questions: list[str] = []
        self.answers: list[Answer | Exception] = []

    def check_ollama(self) -> None:
        self.checks += 1

    def search(self, conn: object, question: str) -> list[Result]:
        self.questions.append(question)
        return [PAYMENT]

    def answer(self, question: str, results: list[Result]) -> Answer:
        result = self.answers.pop(0) if self.answers else FOUND
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture
def fakes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Fakes:
    fake = Fakes()
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "askdoc.db"))
    monkeypatch.setattr(main, "check_ollama", fake.check_ollama)
    monkeypatch.setattr(main, "search", fake.search)
    monkeypatch.setattr(main, "answer", fake.answer)
    return fake


def typed(monkeypatch: pytest.MonkeyPatch, *lines: str | type[BaseException]) -> None:
    """Fake keyboard: each line is returned by input(), an exception type is raised."""
    queue: Iterator[str | type[BaseException]] = iter(lines)

    def fake_input(prompt: str = "") -> str:
        line = next(queue)
        if isinstance(line, type):
            raise line
        return line

    monkeypatch.setattr("builtins.input", fake_input)


# --- one question --------------------------------------------------------------------------


def test_r6_one_question_prints_answer_and_sources(
    fakes: Fakes, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main.main(["বৃত্তি কত টাকা মাসে?"]) == 0
    assert capsys.readouterr().out == format_answer(FOUND, [PAYMENT]) + "\n"
    assert fakes.questions == ["বৃত্তি কত টাকা মাসে?"]


def test_c2_r7_not_found_still_exits_0(fakes: Fakes, capsys: pytest.CaptureFixture[str]) -> None:
    fakes.answers = [Answer(False, "", ())]
    assert main.main(["Is there a swimming pool?"]) == 0
    assert capsys.readouterr().out == NOT_FOUND + "\n"


def test_r7_wrong_usage(fakes: Fakes, capsys: pytest.CaptureFixture[str]) -> None:
    assert main.main(["one", "two"]) == 2
    assert capsys.readouterr().err.startswith('usage: python -m askdoc.main ["<question>"]')


def test_c9_ollama_down_at_start(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def down() -> None:
        raise AskError(
            "cannot reach Ollama at http://localhost:11434: start it with `ollama serve`"
        )

    monkeypatch.setattr(main, "check_ollama", down)
    assert main.main(["How much?"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("error: cannot reach Ollama")
    assert "Traceback" not in err
    assert fakes.questions == []  # no search, so the embedding model never loaded


def test_c9_no_files_saved_is_a_setup_error(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def empty(conn: object, question: str) -> list[Result]:
        raise SearchError("no files saved, add a PDF first")

    monkeypatch.setattr(main, "search", empty)
    assert main.main(["How much?"]) == 1
    assert capsys.readouterr().err == "error: no files saved, add a PDF first\n"


def test_c9_question_error_in_one_shot_exits_1(
    fakes: Fakes, capsys: pytest.CaptureFixture[str]
) -> None:
    fakes.answers = [AskError("Ollama did not answer within 120 s")]
    assert main.main(["How much?"]) == 1
    assert capsys.readouterr().err == "error: Ollama did not answer within 120 s\n"


# --- loop ----------------------------------------------------------------------------------


def test_c8_r6_loop_asks_until_exit(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    typed(monkeypatch, "বৃত্তি কত টাকা মাসে?", "   ", "Renewal?", "exit")
    assert main.main([]) == 0
    out = capsys.readouterr().out
    assert out.startswith("askdoc: ask about your saved PDFs (exit to stop)\n")
    assert out.count("Sources:") == 2
    assert fakes.questions == ["বৃত্তি কত টাকা মাসে?", "Renewal?"]  # blank line skipped
    assert fakes.checks == 1  # Ollama checked once, not per question


@pytest.mark.parametrize("stop", ["quit", " EXIT ", EOFError, KeyboardInterrupt])
def test_c8_loop_stops_cleanly(
    fakes: Fakes,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    stop: str | type[BaseException],
) -> None:
    typed(monkeypatch, stop)
    assert main.main([]) == 0
    assert "Traceback" not in capsys.readouterr().err
    assert fakes.questions == []


def test_c9_loop_continues_after_a_question_error(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fakes.answers = [AskError("Ollama did not answer within 120 s"), FOUND]
    typed(monkeypatch, "first", "second", "exit")
    assert main.main(["-q"]) == 0  # quiet: stderr holds only the error (step 8a log off)
    captured = capsys.readouterr()
    assert captured.err == "error: Ollama did not answer within 120 s\n"
    assert captured.out.count("Sources:") == 1
    assert fakes.questions == ["first", "second"]


def test_c9_loop_stops_on_setup_error(
    fakes: Fakes, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def mismatch(conn: object, question: str) -> list[Result]:
        raise SearchError("saved with another model: re-embed")

    monkeypatch.setattr(main, "search", mismatch)
    typed(monkeypatch, "first", "second", "exit")
    assert main.main([]) == 1
    assert capsys.readouterr().err == "error: saved with another model: re-embed\n"
