"""What every stage shares: the data types, the errors, the interfaces and the common rules.

Stages import from here, never the other way round.
"""

import unicodedata
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

import numpy as np

NOT_FOUND = "Not found in the document"

Verdict = Literal["OK", "EMPTY", "LEGACY_FONT", "CHECK"]


class AskdocError(Exception):
    """Something the user can fix, with a one-line message for them."""


class ModelMismatchError(AskdocError):
    """The database was built with another embedding model."""


@dataclass(frozen=True)
class Page:
    source: str  # file name only
    number: int  # 1-based, matches the page number a reader sees
    text: str
    verdict: Verdict
    note: str  # empty when verdict is OK


@dataclass(frozen=True)
class Piece:
    source: str  # file name only
    page: int
    number: int  # 1-based, across the whole file
    heading: str  # "" when no heading has been seen yet
    text: str  # clean text, used for quoting

    @property
    def embed_text(self) -> str:
        return prefix(self.source, self.heading) + self.text


def prefix(source: str, heading: str) -> str:
    return f"{source} › {heading}: " if heading else f"{source}: "


@dataclass(frozen=True)
class Result:
    score: float
    piece: Piece


@dataclass(frozen=True)
class Answer:
    found: bool
    text: str
    cited: tuple[int, ...]  # positions in the list of pieces given, starting at 1


NO_ANSWER = Answer(False, "", ())


@dataclass(frozen=True)
class Reply:
    """The LLM's text as sent, and the tokens it read and wrote (None when not reported)."""

    text: str
    input_tokens: int | None
    output_tokens: int | None


@runtime_checkable
class Embedder(Protocol):
    """Turns texts into vectors of length 1. The same model must save and search."""

    name: str
    loaded: bool  # False until the model is in memory

    # A method, not a property: on Python 3.11 isinstance() reads every attribute,
    # and reading a property here would load the model.
    def max_tokens(self) -> int: ...

    def embed(self, texts: list[str]) -> np.ndarray: ...


@runtime_checkable
class LLM(Protocol):
    """Writes the answer from the rules (system) and the pieces plus question (prompt)."""

    name: str

    def check(self) -> None: ...

    def complete(self, system: str, prompt: str) -> Reply: ...


def is_bengali(ch: str) -> bool:
    """A letter, sign or digit of the Bengali block."""
    return "\u0980" <= ch <= "\u09ff"


def normalize(text: str) -> str:
    """One Unicode form (NFC), so the same Bengali word is always the same characters."""
    return unicodedata.normalize("NFC", text)


def check_model(saved: str | None, current: str) -> None:
    """Refuse to mix vectors from two embedding models. None means nothing is saved yet."""
    if saved is not None and saved != current:
        raise ModelMismatchError(
            f"database was built with {saved}, not {current}; "
            "re-embed everything or switch the model back"
        )
