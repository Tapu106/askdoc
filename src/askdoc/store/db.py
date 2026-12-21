"""Save pieces and their vectors in a local SQLite file, so questions never re-read the PDF.

Storage only: reading, cutting and embedding a file happen in askdoc/add.py.
"""

import logging
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from askdoc import config
from askdoc.domain import AskdocError, Piece
from askdoc.log import plural, setup_log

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

USAGE = "usage: python -m askdoc.store.db remove <name> | list  (add: python -m askdoc.add)"


class DbError(AskdocError):
    """A file that cannot be added or removed, with a message for the user."""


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


def find_by_hash(conn: sqlite3.Connection, file_hash: str) -> str | None:
    """The name a file with this content is saved under, if any."""
    row = conn.execute("SELECT name FROM sources WHERE hash = ?", (file_hash,)).fetchone()
    return row[0] if row else None


def saved_model(conn: sqlite3.Connection) -> str | None:
    """The embedding model the saved vectors came from; None when nothing is saved."""
    row = conn.execute("SELECT model FROM sources LIMIT 1").fetchone()
    return row[0] if row else None


def save_file(
    conn: sqlite3.Connection,
    name: str,
    file_hash: str,
    model: str,
    pieces: list[Piece],
    vectors: np.ndarray,
) -> bool:
    """Save a file's pieces and vectors in one transaction, replacing a file of the same name.

    Returns True when an older version was replaced.
    """
    with conn:  # one transaction: commits at the end, rolls back on any error
        replaced = conn.execute("DELETE FROM sources WHERE name = ?", (name,)).rowcount
        added = datetime.now().strftime("%Y-%m-%d %H:%M")
        source_id = conn.execute(
            "INSERT INTO sources (name, hash, model, added) VALUES (?, ?, ?, ?)",
            (name, file_hash, model, added),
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
    return bool(replaced)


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
    if (command, len(args)) not in {("remove", 2), ("list", 1)}:
        print(USAGE, file=sys.stderr)
        return 2

    conn = connect(Path(config.DB_PATH))
    try:
        if command == "remove":
            print(f"{args[1]}: removed {remove_file(conn, args[1])} pieces")
        else:
            sources = list_sources(conn)
            width = max((len(s.name) for s in sources), default=0)
            for s in sources:
                print(f"{s.name:<{width}}   {s.pieces:>3} pieces   {s.model}   added {s.added}")
            if not sources:
                print("no files saved")
    except DbError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except sqlite3.Error as error:
        print(f"error: cannot {' '.join(args)}: {error}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
