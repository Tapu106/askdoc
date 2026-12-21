"""Shared test helpers: a fake embedding model, and the real one, created once per run."""

from collections.abc import Callable

import numpy as np
import pytest

from askdoc import config

Vectors = Callable[[list[str]], np.ndarray]


def unit_rows(texts: list[str]) -> np.ndarray:
    return np.ones((len(texts), 1024), dtype=np.float32) / 32  # length 1


class FakeEmbedder:
    """Stands in for the real model: vectors come from `vectors(texts)`; every call is recorded."""

    def __init__(
        self, vectors: Vectors = unit_rows, name: str = config.EMBED_MODEL, limit: int = 8190
    ) -> None:
        self.vectors = vectors
        self.name = name
        self.limit = limit
        self.loaded = True
        self.calls: list[list[str]] = []
        self.last: np.ndarray | None = None

    def max_tokens(self) -> int:
        return self.limit

    def embed(self, texts: list[str]) -> np.ndarray:
        self.calls.append(list(texts))
        self.last = self.vectors(texts)
        return self.last


@pytest.fixture(scope="session")
def real_embedder() -> object:
    """BAAI/bge-m3 from the cache; it loads on first use and stays loaded for the run."""
    from askdoc.store.embed import SentenceEmbedder

    return SentenceEmbedder()
