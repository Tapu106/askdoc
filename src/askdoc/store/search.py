"""Find the saved pieces closest in meaning to a question."""

import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from askdoc import config
from askdoc.ingest.chunk import Piece
from askdoc.store.db import connect, load_pieces
from askdoc.store.embed import embed_question

NOT_FOUND = "Not found in the document"
PREVIEW_CHARS = 60


class SearchError(Exception):
    """The database cannot be searched, with a message for the user."""


@dataclass(frozen=True)
class Result:
    score: float
    piece: Piece


def top_pieces(conn: sqlite3.Connection, question: str) -> list[Result]:
    """The SEARCH_TOP_K closest pieces, best first, whatever their score."""
    pieces, vectors, model = load_pieces(conn)  # checked first, so errors come before the model
    if not pieces:
        raise SearchError("no files saved, add a PDF first")
    if model != config.EMBED_MODEL:
        raise SearchError(
            f"database was built with {model}, not {config.EMBED_MODEL}; "
            "re-embed everything or switch the model back"
        )
    scores = vectors @ embed_question(question)  # vectors have length 1, so this is cosine
    order = np.argsort(-scores, kind="stable")[: config.SEARCH_TOP_K]  # ties keep reading order
    return [Result(float(scores[i]), pieces[i]) for i in order]


def search(conn: sqlite3.Connection, question: str) -> list[Result]:
    """The closest pieces that score at least SEARCH_THRESHOLD. Empty means not found."""
    return [r for r in top_pieces(conn, question) if r.score >= config.SEARCH_THRESHOLD]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print('usage: python -m askdoc.store.search "<question>"', file=sys.stderr)
        return 2
    conn = connect(Path(config.DB_PATH))
    try:
        results = top_pieces(conn, args[0])
    except (SearchError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    finally:
        conn.close()

    source_width = max(len(r.piece.source) for r in results)
    heading_width = max(len(r.piece.heading) for r in results)
    kept = 0
    for r in results:
        passed = r.score >= config.SEARCH_THRESHOLD
        kept += passed
        text = " ".join(r.piece.text.split())
        preview = text if len(text) <= PREVIEW_CHARS else text[:PREVIEW_CHARS] + "…"
        print(
            f"{r.score:.2f}  {'pass ' if passed else 'below'}  "
            f"{r.piece.source:<{source_width}}  page {r.piece.page}  "
            f"{r.piece.heading:<{heading_width}}  {preview}"
        )
    threshold = f"{config.SEARCH_THRESHOLD:.2f}"
    print(f"kept {kept} of {len(results)} pieces (threshold {threshold})" if kept else NOT_FOUND)
    return 0


if __name__ == "__main__":
    sys.exit(main())
