"""Add a PDF: read it, cut it into pieces, embed them and save them (steps 1-4).

python -m askdoc.add samples/sample_long.pdf
"""

import hashlib
import logging
import sqlite3
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from askdoc import config
from askdoc.domain import AskdocError, Embedder, check_model
from askdoc.ingest.chunk import chunk_pages
from askdoc.ingest.read import read_pdf
from askdoc.log import plural, setup_log
from askdoc.store.db import DbError, connect, count_pieces, find_by_hash, save_file, saved_model
from askdoc.store.embed import SentenceEmbedder, embed_pieces

log = logging.getLogger("askdoc.add")  # not __name__: run as a command it is "__main__"

USAGE = "usage: python -m askdoc.add <file.pdf>"


@dataclass(frozen=True)
class Added:
    status: str  # "saved", "replaced", "unchanged" or "copy"
    name: str  # the name the file is saved under
    pieces: int


def add_file(conn: sqlite3.Connection, path: Path, embedder: Embedder) -> Added:
    """Read, chunk and embed a PDF, then save it in one transaction. Unchanged files are skipped."""
    pages = read_pdf(path)  # first, so a missing or locked file gives its usual error
    name = path.name
    log.info(f"step 1  read {name}: {plural(len(pages), 'page')}")
    file_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    same = find_by_hash(conn, file_hash)
    if same:
        return Added("unchanged" if same == name else "copy", same, count_pieces(conn, same))

    check_model(saved_model(conn), embedder.name)
    pieces = chunk_pages(pages)
    if not pieces:
        raise DbError(f"{name}: no pieces, every page is empty or unreadable")
    log.info(f"step 2  cut into {plural(len(pieces), 'piece')}")
    start = time.perf_counter()
    vectors = embed_pieces(pieces, embedder)  # slow and can fail: done before anything is written
    seconds = time.perf_counter() - start
    count = plural(len(pieces), "piece")
    log.info(f"step 3  embedded {count} with {embedder.name} ({seconds:.1f} s)")

    replaced = save_file(conn, name, file_hash, embedder.name, pieces, vectors)
    return Added("replaced" if replaced else "saved", name, len(pieces))


def add_message(result: Added) -> str:
    if result.status == "unchanged":
        return f"{result.name}: unchanged, skipped"
    if result.status == "copy":
        return f"same content as {result.name}, already saved, skipped"
    return f"{result.name}: {result.status} {result.pieces} pieces to {config.DB_PATH}"


def main(argv: list[str] | None = None, embedder: Embedder | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    quiet = any(a in ("-q", "--quiet") for a in args)
    args = [a for a in args if a not in ("-q", "--quiet")]
    setup_log(quiet)
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2

    conn = connect(Path(config.DB_PATH))
    try:
        print(add_message(add_file(conn, Path(args[0]), embedder or SentenceEmbedder())))
    except AskdocError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # model download or database problems, several error types
        print(f"error: cannot add {args[0]}: {error}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
