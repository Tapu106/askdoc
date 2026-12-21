"""Save pieces and their vectors in a local SQLite file, so questions never re-read the PDF."""

import hashlib
import logging
import sqlite3
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from askdoc import config
from askdoc.ingest.chunk import Piece, chunk_pages
from askdoc.ingest.read import ReadError, read_pdf
from askdoc.log import plural, setup_log
from askdoc.store.embed import embed_pieces

log = logging.getLogger("askdoc.store.db")  # not __name__: run as a command it is "__main__"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    hash TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL,
    added TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pieces (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    page INTEGER NOT NULL,
    number INTEGER NOT NULL,
    heading TEXT NOT NULL,
    text TEXT NOT NULL,
    vector BLOB NOT NULL
);
"""

USAGE = "usage: python -m askdoc.store.db add <file.pdf> | remove <name> | list"


class DbError(Exception):
    """A file that cannot be added or removed, with a message for the user."""


@dataclass(frozen=True)
class Added:
    status: str  # "saved", "replaced", "unchanged" or "copy"
    name: str  # the name the file is saved under
    pieces: int


@dataclass(frozen=True)
class Source:
    name: str
    pieces: int
    model: str
    added: str


def connect(path: Path) -> sqlite3.Connection:
    """Open the database, creating its folder and tables if missing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")  # off by default in SQLite; needed for CASCADE
    conn.executescript(SCHEMA)
    return conn


def add_file(conn: sqlite3.Connection, path: Path) -> Added:
    """Read, chunk and embed a PDF, then save it in one transaction. Unchanged files are skipped."""
    pages = read_pdf(path)  # first, so a missing or locked file gives its usual error
    name = path.name
    log.info(f"step 1  read {name}: {plural(len(pages), 'page')}")
    file_hash = hashlib.sha256(path.read_bytes()).hexdigest()

    same = conn.execute("SELECT name FROM sources WHERE hash = ?", (file_hash,)).fetchone()
    if same:
        saved = count_pieces(conn, same[0])
        return Added("unchanged" if same[0] == name else "copy", same[0], saved)

    other = conn.execute(
        "SELECT model FROM sources WHERE model != ? LIMIT 1", (config.EMBED_MODEL,)
    ).fetchone()
    if other:
        raise DbError(
            f"database was built with {other[0]}, not {config.EMBED_MODEL}; "
            "re-embed everything or switch the model back"
        )

    pieces = chunk_pages(pages)
    if not pieces:
        raise DbError(f"{name}: no pieces, every page is empty or unreadable")
    log.info(f"step 2  cut into {plural(len(pieces), 'piece')}")
    start = time.perf_counter()
    vectors = embed_pieces(pieces)  # slow and can fail: done before anything is written
    seconds = time.perf_counter() - start
    count = plural(len(pieces), "piece")
    log.info(f"step 3  embedded {count} with {config.EMBED_MODEL} ({seconds:.1f} s)")

    with conn:  # one transaction: commits at the end, rolls back on any error
        replaced = conn.execute("DELETE FROM sources WHERE name = ?", (name,)).rowcount
        added = datetime.now().strftime("%Y-%m-%d %H:%M")
        source_id = conn.execute(
            "INSERT INTO sources (name, hash, model, added) VALUES (?, ?, ?, ?)",
            (name, file_hash, config.EMBED_MODEL, added),
        ).lastrowid
        conn.executemany(
            "INSERT INTO pieces (source_id, page, number, heading, text, vector) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (source_id, p.page, p.number, p.heading, p.text, v.astype(np.float32).tobytes())
                for p, v in zip(pieces, vectors, strict=True)
            ],
        )
    db_file = Path(conn.execute("PRAGMA database_list").fetchone()[2]).name
    log.info(f"step 4  saved {plural(len(pieces), 'piece')} to {db_file}")
    return Added("replaced" if replaced else "saved", name, len(pieces))


def remove_file(conn: sqlite3.Connection, name: str) -> int:
    """Remove a saved file and its pieces. Returns how many pieces went."""
    pieces = count_pieces(conn, name)
    with conn:
        if not conn.execute("DELETE FROM sources WHERE name = ?", (name,)).rowcount:
            raise DbError(f"{name} is not saved")
    return pieces


def count_pieces(conn: sqlite3.Connection, name: str) -> int:
    return conn.execute(
        "SELECT COUNT(*) FROM pieces JOIN sources ON sources.id = pieces.source_id "
        "WHERE sources.name = ?",
        (name,),
    ).fetchone()[0]


def list_sources(conn: sqlite3.Connection) -> list[Source]:
    rows = conn.execute(
        "SELECT name, COUNT(pieces.id), model, added FROM sources "
        "LEFT JOIN pieces ON pieces.source_id = sources.id GROUP BY sources.id ORDER BY name"
    )
    return [Source(*row) for row in rows]


def load_pieces(conn: sqlite3.Connection) -> tuple[list[Piece], np.ndarray, str | None]:
    """All saved pieces in order, their vectors as one array, and the model that made them."""
    rows = conn.execute(
        "SELECT name, page, number, heading, text, vector, model FROM pieces "
        "JOIN sources ON sources.id = pieces.source_id ORDER BY sources.id, number"
    ).fetchall()
    if not rows:
        return [], np.empty((0, 0), dtype=np.float32), None
    pieces = [Piece(*row[:5]) for row in rows]  # name, page, number, heading, text
    vectors = np.stack([np.frombuffer(row[5], dtype=np.float32) for row in rows])
    return pieces, vectors, rows[0][6]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    quiet = any(a in ("-q", "--quiet") for a in args)
    args = [a for a in args if a not in ("-q", "--quiet")]
    setup_log(quiet)
    command = args[0] if args else ""
    if (command, len(args)) not in {("add", 2), ("remove", 2), ("list", 1)}:
        print(USAGE, file=sys.stderr)
        return 2

    conn = connect(Path(config.DB_PATH))
    try:
        if command == "add":
            result = add_file(conn, Path(args[1]))
            print(add_message(result))
        elif command == "remove":
            print(f"{args[1]}: removed {remove_file(conn, args[1])} pieces")
        else:
            sources = list_sources(conn)
            width = max((len(s.name) for s in sources), default=0)
            for s in sources:
                print(f"{s.name:<{width}}   {s.pieces:>3} pieces   {s.model}   added {s.added}")
            if not sources:
                print("no files saved")
    except (ReadError, DbError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # model download or database problems, several error types
        print(f"error: cannot {command} {args[1]}: {error}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    return 0


def add_message(result: Added) -> str:
    if result.status == "unchanged":
        return f"{result.name}: unchanged, skipped"
    if result.status == "copy":
        return f"same content as {result.name}, already saved, skipped"
    return f"{result.name}: {result.status} {result.pieces} pieces to {config.DB_PATH}"


if __name__ == "__main__":
    sys.exit(main())
