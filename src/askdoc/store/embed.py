"""Turn pieces into vectors: lists of numbers where close meaning gives close vectors."""

import sys
import unicodedata
from functools import cache
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from askdoc import config
from askdoc.ingest.chunk import Piece, chunk_pages, count_tokens
from askdoc.ingest.read import ReadError, read_pdf
from askdoc.report import table_cell, write_report

# The model adds a start and an end token to every text.
SPECIAL_TOKENS = 2


@cache
def load_model() -> SentenceTransformer:
    """Load the model once; the first call downloads it (about 2.3 GB) and caches it."""
    return SentenceTransformer(config.EMBED_MODEL, device="cpu")  # CPU for steady numbers


def embed_texts(texts: list[str]) -> np.ndarray:
    """One vector of length 1 per text, in order. Shape (len(texts), model size)."""
    return load_model().encode(texts, batch_size=config.EMBED_BATCH_SIZE, normalize_embeddings=True)


def embed_pieces(pieces: list[Piece]) -> np.ndarray:
    """Embed each piece's embed_text with the passage prefix. Vector N belongs to piece N."""
    if not pieces:
        return np.empty((0, 0), dtype=np.float32)
    limit = load_model().max_seq_length - SPECIAL_TOKENS
    texts = [config.EMBED_PASSAGE_PREFIX + piece.embed_text for piece in pieces]
    for piece, text in zip(pieces, texts, strict=True):
        tokens = count_tokens(text)
        if tokens > limit:  # the model would cut the end off silently
            raise ValueError(
                f"piece {piece.number} has {tokens} tokens, over the model limit of {limit}"
            )
    return embed_texts(texts)


def embed_question(question: str) -> np.ndarray:
    """Clean the question like the PDF text, then embed it with the query prefix. Shape (size,)."""
    text = " ".join(unicodedata.normalize("NFC", question).split())
    if not text:
        raise ValueError("empty question")
    text = config.EMBED_QUERY_PREFIX + text
    tokens = count_tokens(text)
    if tokens > config.QUESTION_MAX_TOKENS:
        raise ValueError(
            f"question has {tokens} tokens, over the limit of {config.QUESTION_MAX_TOKENS}"
        )
    return embed_texts([text])[0]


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
    try:
        model = load_model()
    except Exception as error:  # download or cache problems, several error types
        print(f"error: cannot load model {config.EMBED_MODEL}: {error}", file=sys.stderr)
        return 1

    pieces = chunk_pages(pages)
    vectors = embed_pieces(pieces)
    line = summary(pages[0].source, len(pieces), model.get_sentence_embedding_dimension())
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
