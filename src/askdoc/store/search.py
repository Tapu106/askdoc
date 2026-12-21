"""Find the saved pieces closest in meaning to a question."""

import logging
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from askdoc import config
from askdoc.ingest.chunk import Piece
from askdoc.log import plural
from askdoc.store.db import connect, load_pieces
from askdoc.store.embed import embed_question, load_model

log = logging.getLogger(__name__)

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
    loading = load_model.cache_info().currsize == 0  # first question of the run loads it
    start = time.perf_counter()
    question_vector = embed_question(question)
    seconds = time.perf_counter() - start
    note = ", includes loading the model" if loading else ""
    log.info(f"step 5  question embedded with {config.EMBED_MODEL} ({seconds:.1f} s{note})")

    scores = vectors @ question_vector  # vectors have length 1, so this is cosine
    order = np.argsort(-scores, kind="stable")[: config.SEARCH_TOP_K]  # ties keep reading order
    top = [Result(float(scores[i]), pieces[i]) for i in order]
    kept = sum(r.score >= config.SEARCH_THRESHOLD for r in top)
    log.info(
        f"step 6  compared with {plural(len(pieces), 'saved piece')}: kept {kept} of top "
        f"{len(top)} (best {top[0].score:.2f}, threshold {config.SEARCH_THRESHOLD:.2f})"
    )
    return top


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
