"""Turn pieces into vectors: lists of numbers where close meaning gives close vectors."""

import sys
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from askdoc import config
from askdoc.domain import AskdocError, Embedder, Piece, normalize
from askdoc.ingest.chunk import chunk_pages, count_tokens
from askdoc.ingest.read import ReadError, read_pdf
from askdoc.report import table_cell, write_report

# The model adds a start and an end token to every text.
SPECIAL_TOKENS = 2


class SentenceEmbedder:
    """The embedding model from config, on the CPU. Loads on first use, then stays loaded."""

    def __init__(self, name: str = config.EMBED_MODEL) -> None:
        self.name = name
        self._model: SentenceTransformer | None = None

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def model(self) -> SentenceTransformer:
        """The first call downloads the model (about 2.3 GB) once and caches it on disk."""
        if self._model is None:
            self._model = SentenceTransformer(self.name, device="cpu")  # CPU for steady numbers
        return self._model

    def max_tokens(self) -> int:
        return self.model().max_seq_length - SPECIAL_TOKENS

    def embed(self, texts: list[str]) -> np.ndarray:
        """One vector of length 1 per text, in order. Shape (len(texts), model size)."""
        return self.model().encode(
            texts, batch_size=config.EMBED_BATCH_SIZE, normalize_embeddings=True
        )


def embed_pieces(pieces: list[Piece], embedder: Embedder) -> np.ndarray:
    """Embed each piece's embed_text with the passage prefix. Vector N belongs to piece N."""
    if not pieces:
        return np.empty((0, 0), dtype=np.float32)
    limit = embedder.max_tokens()
    texts = [config.EMBED_PASSAGE_PREFIX + piece.embed_text for piece in pieces]
    for piece, text in zip(pieces, texts, strict=True):
        tokens = count_tokens(text)
        if tokens > limit:  # the model would cut the end off silently
            raise ValueError(
                f"piece {piece.number} has {tokens} tokens, over the model limit of {limit}"
            )
    return embedder.embed(texts)


def embed_question(question: str, embedder: Embedder) -> np.ndarray:
    """Clean the question like the PDF text, then embed it with the query prefix. Shape (size,)."""
    text = " ".join(normalize(question).split())
    if not text:
        raise AskdocError("empty question")
    text = config.EMBED_QUERY_PREFIX + text
    tokens = count_tokens(text)
    if tokens > config.QUESTION_MAX_TOKENS:
        raise AskdocError(
            f"question has {tokens} tokens, over the limit of {config.QUESTION_MAX_TOKENS}"
        )
    return embedder.embed([text])[0]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m askdoc.store.embed <file.pdf>", file=sys.stderr)
        return 2
    try:
        pages = read_pdf(Path(args[0]))
    except ReadError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    embedder = SentenceEmbedder()
    try:
        size = embedder.model().get_sentence_embedding_dimension()
    except Exception as error:  # download or cache problems, several error types
        print(f"error: cannot load model {embedder.name}: {error}", file=sys.stderr)
        return 1

    pieces = chunk_pages(pages)
    vectors = embed_pieces(pieces, embedder)
    line = summary(pages[0].source, len(pieces), size)
    path = write_report(pages[0].source, "embeddings", embeddings_report(line, pieces, vectors))
    print(line)
    print(f"report: {path.as_posix()}")
    return 0


def summary(source: str, count: int, size: int) -> str:
    return f"{source}: {count} pieces embedded with {config.EMBED_MODEL}, {size} numbers each"


def embeddings_report(line: str, pieces: list[Piece], vectors: np.ndarray) -> str:
    """Markdown report: one row per vector, then every piece's similarity to every other."""
    lines = [
        f"# {line.split(':')[0]}: embeddings",
        "",
        line,
        "",
        "| Piece | Page | Heading | Size | Length | First 5 numbers |",
        "|---:|---:|---|---:|---:|---|",
    ]
    for piece, vector in zip(pieces, vectors, strict=True):
        heading = table_cell(piece.heading or "(none)")
        first = ", ".join(f"{x:.3f}" for x in vector[:5])
        length = f"{np.linalg.norm(vector):.3f}"
        cells = [str(piece.number), str(piece.page), heading, str(len(vector)), length, first]
        lines.append("| " + " | ".join(cells) + " |")

    numbers = [str(piece.number) for piece in pieces]
    lines += [
        "",
        "## Similarity",
        "",
        "Score of each piece against each other piece: 1.00 is the same text, "
        "higher means closer meaning.",
        "",
        "| Piece | " + " | ".join(numbers) + " |",
        "|---:|" + "---:|" * len(numbers),
    ]
    for number, row in zip(numbers, vectors @ vectors.T, strict=True):
        lines.append(f"| {number} | " + " | ".join(f"{score:.2f}" for score in row) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
