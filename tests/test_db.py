"""Step 4 tests: askdoc/store/db.py, and askdoc/add.py which adds a file since step 10.
Case and requirement ids (C1, R3, ...) refer to steps/04-save.md.

Most tests use a fake embedder, so they are fast. The command test uses the real model
from the cache (downloaded by the step 3 tests).
"""

import hashlib
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import fitz
import numpy as np
import pytest
from askdoc.add import add_file
from askdoc.domain import ModelMismatchError
from conftest import FakeEmbedder

from askdoc import config
from askdoc.ingest.chunk import chunk_pages
from askdoc.ingest.read import ReadError, read_pdf
from askdoc.store.db import DbError, connect, list_sources, load_pieces, remove_file

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
CLEAN = SAMPLES / "sample_clean.pdf"  # 3 pieces
LONG = SAMPLES / "sample_long.pdf"  # 4 pieces


@pytest.fixture
def fake() -> FakeEmbedder:
    """Random but fixed vectors, 1024 numbers each, different on every call."""

    def vectors(texts: list[str]) -> np.ndarray:
        rng = np.random.default_rng(len(embedder.calls))
        return rng.standard_normal((len(texts), 1024)).astype(np.float32)

    embedder = FakeEmbedder(vectors)
    return embedder


@pytest.fixture
def conn(tmp_path: Path) -> sqlite3.Connection:
    return connect(tmp_path / "askdoc.db")


def count(conn: sqlite3.Connection, table: str) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def copy(source: Path, target: Path) -> Path:
    shutil.copyfile(source, target)
    return target


# --- schema --------------------------------------------------------------------------------


def test_r1_two_tables_with_their_columns(conn: sqlite3.Connection) -> None:
    def columns(table: str) -> set[str]:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}

    assert columns("sources") == {"id", "name", "hash", "model", "added"}
    assert columns("pieces") == {
        "id", "source_id", "page", "number", "heading", "text", "vector",
    }  # fmt: skip


def test_r2_database_path_in_config() -> None:
    assert config.DB_PATH == "data/askdoc.db"


def test_c10_missing_folder_is_created(tmp_path: Path) -> None:
    path = tmp_path / "data" / "nested" / "askdoc.db"
    connect(path)
    assert path.exists()


# --- add -----------------------------------------------------------------------------------


def test_c1_r1_new_file_saved_with_hash_and_model(
    conn: sqlite3.Connection, fake: FakeEmbedder
) -> None:
    result = add_file(conn, CLEAN, fake)
    assert (result.status, result.name, result.pieces) == ("saved", "sample_clean.pdf", 3)
    name, hash_, model = conn.execute("SELECT name, hash, model FROM sources").fetchone()
    assert name == "sample_clean.pdf"
    assert hash_ == hashlib.sha256(CLEAN.read_bytes()).hexdigest()
    assert model == config.EMBED_MODEL
    assert count(conn, "pieces") == 3


def test_r3_r4_r5_pieces_and_vectors_read_back_exactly(
    conn: sqlite3.Connection, fake: FakeEmbedder
) -> None:
    add_file(conn, CLEAN, fake)
    pieces, vectors, model = load_pieces(conn)
    assert pieces == chunk_pages(read_pdf(CLEAN))
    assert vectors.dtype == np.float32
    assert np.array_equal(vectors, fake.last)  # bit for bit
    assert model == config.EMBED_MODEL
    assert len(conn.execute("SELECT vector FROM pieces").fetchone()[0]) == 1024 * 4


def test_r5_empty_database_loads_nothing(conn: sqlite3.Connection) -> None:
    pieces, vectors, model = load_pieces(conn)
    assert (pieces, len(vectors), model) == ([], 0, None)


def test_r5_two_files_load_in_order(conn: sqlite3.Connection, fake: FakeEmbedder) -> None:
    add_file(conn, CLEAN, fake)
    add_file(conn, LONG, fake)
    pieces, vectors, _ = load_pieces(conn)
    assert [(p.source, p.number) for p in pieces] == [
        *[("sample_clean.pdf", n) for n in (1, 2, 3)],
        *[("sample_long.pdf", n) for n in (1, 2, 3, 4)],
    ]
    assert vectors.shape == (7, 1024)


def test_c2_same_file_again_is_skipped_without_embedding(
    conn: sqlite3.Connection, fake: FakeEmbedder
) -> None:
    add_file(conn, CLEAN, fake)
    result = add_file(conn, CLEAN, fake)
    assert (result.status, result.name) == ("unchanged", "sample_clean.pdf")
    assert len(fake.calls) == 1
    assert (count(conn, "sources"), count(conn, "pieces")) == (1, 3)


def test_c3_renamed_copy_is_skipped_and_names_the_saved_file(
    conn: sqlite3.Connection, fake: FakeEmbedder, tmp_path: Path
) -> None:
    add_file(conn, CLEAN, fake)
    result = add_file(conn, copy(CLEAN, tmp_path / "copy.pdf"), fake)
    assert (result.status, result.name) == ("copy", "sample_clean.pdf")
    assert len(fake.calls) == 1
    assert (count(conn, "sources"), count(conn, "pieces")) == (1, 3)


def test_c4_changed_file_replaces_its_pieces(
    conn: sqlite3.Connection, fake: FakeEmbedder, tmp_path: Path
) -> None:
    doc = copy(CLEAN, tmp_path / "doc.pdf")
    add_file(conn, doc, fake)
    copy(LONG, doc)  # same name, new content
    result = add_file(conn, doc, fake)
    assert (result.status, result.name, result.pieces) == ("replaced", "doc.pdf", 4)
    assert (count(conn, "sources"), count(conn, "pieces")) == (1, 4)
    assert conn.execute("SELECT hash FROM sources").fetchone()[0] == (
        hashlib.sha256(LONG.read_bytes()).hexdigest()
    )
    pieces, _, _ = load_pieces(conn)
    assert "Library" in [p.heading for p in pieces]


def test_c5_r6_failure_while_writing_leaves_old_pieces(
    conn: sqlite3.Connection, fake: FakeEmbedder, tmp_path: Path
) -> None:
    doc = copy(CLEAN, tmp_path / "doc.pdf")
    add_file(conn, doc, fake)
    before = load_pieces(conn)
    old_hash = conn.execute("SELECT hash FROM sources").fetchone()[0]
    # Make the database fail on the 4th new piece, after the old ones would be gone.
    conn.execute(
        "CREATE TRIGGER fail BEFORE INSERT ON pieces WHEN NEW.number = 4 "
        "BEGIN SELECT RAISE(ABORT, 'disk full'); END"
    )
    copy(LONG, doc)
    with pytest.raises(sqlite3.Error, match="disk full"):
        add_file(conn, doc, fake)
    after = load_pieces(conn)
    assert after[0] == before[0]
    assert np.array_equal(after[1], before[1])
    assert conn.execute("SELECT hash FROM sources").fetchone()[0] == old_hash


def test_c5_embedding_failure_writes_nothing(conn: sqlite3.Connection) -> None:
    def broken(texts: list[str]) -> np.ndarray:
        raise RuntimeError("out of memory")

    with pytest.raises(RuntimeError):
        add_file(conn, CLEAN, FakeEmbedder(broken))
    assert (count(conn, "sources"), count(conn, "pieces")) == (0, 0)


def test_c6_other_model_in_database_refuses_new_file(
    conn: sqlite3.Connection, fake: FakeEmbedder
) -> None:
    add_file(conn, CLEAN, fake)
    other = FakeEmbedder(name="intfloat/multilingual-e5-small")
    with pytest.raises(ModelMismatchError, match="re-embed"):
        add_file(conn, LONG, other)
    assert other.calls == []
    assert (count(conn, "sources"), count(conn, "pieces")) == (1, 3)


def test_c8_pdf_without_pieces_saves_nothing(
    conn: sqlite3.Connection, fake: FakeEmbedder, tmp_path: Path
) -> None:
    blank = tmp_path / "blank.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(blank)
    with pytest.raises(DbError, match="no pieces"):
        add_file(conn, blank, fake)
    assert fake.calls == []
    assert count(conn, "sources") == 0


def test_c9_unreadable_pdf_saves_nothing(conn: sqlite3.Connection, fake: FakeEmbedder) -> None:
    with pytest.raises(ReadError):
        add_file(conn, SAMPLES / "sample_locked.pdf", fake)
    assert count(conn, "sources") == 0


# --- remove and list -----------------------------------------------------------------------


def test_c7_r7_remove_takes_its_pieces(conn: sqlite3.Connection, fake: FakeEmbedder) -> None:
    add_file(conn, CLEAN, fake)
    add_file(conn, LONG, fake)
    assert remove_file(conn, "sample_clean.pdf") == 3
    assert [s.name for s in list_sources(conn)] == ["sample_long.pdf"]
    assert count(conn, "pieces") == 4
    cascade = [row for row in conn.execute("PRAGMA foreign_key_list(pieces)")]
    assert cascade[0][2] == "sources" and cascade[0][6] == "CASCADE"


def test_c7_remove_unknown_name(conn: sqlite3.Connection) -> None:
    with pytest.raises(DbError, match="not saved"):
        remove_file(conn, "missing.pdf")


def test_list_sources(conn: sqlite3.Connection, fake: FakeEmbedder) -> None:
    add_file(conn, CLEAN, fake)
    [source] = list_sources(conn)
    assert (source.name, source.pieces, source.model) == ("sample_clean.pdf", 3, config.EMBED_MODEL)
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d", source.added)


# --- commands ------------------------------------------------------------------------------


def run(module: str, *args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env={**os.environ, "HF_HUB_OFFLINE": "1"},
    )


def test_r8_c10_commands_add_list_remove(tmp_path: Path) -> None:
    """Real model, from the cache."""
    added = run("askdoc.add", str(CLEAN), cwd=tmp_path)
    assert added.returncode == 0, added.stderr
    assert added.stdout == "sample_clean.pdf: saved 3 pieces to data/askdoc.db\n"
    assert (tmp_path / "data" / "askdoc.db").exists()

    again = run("askdoc.add", str(CLEAN), cwd=tmp_path)
    assert again.stdout == "sample_clean.pdf: unchanged, skipped\n"

    listed = run("askdoc.store.db", "list", cwd=tmp_path)
    assert listed.returncode == 0
    assert re.fullmatch(
        r"sample_clean\.pdf +3 pieces +BAAI/bge-m3 +added \d{4}-\d\d-\d\d \d\d:\d\d\n",
        listed.stdout,
    )

    removed = run("askdoc.store.db", "remove", "sample_clean.pdf", cwd=tmp_path)
    assert removed.stdout == "sample_clean.pdf: removed 3 pieces\n"
    assert run("askdoc.store.db", "list", cwd=tmp_path).stdout == "no files saved\n"


def test_r8_command_errors(tmp_path: Path) -> None:
    for args in [(), ("add", "x.pdf"), ("rename", "x.pdf")]:
        usage = run("askdoc.store.db", *args, cwd=tmp_path)
        assert usage.returncode == 2
        assert usage.stderr.startswith("usage: python -m askdoc.store.db")

    for args in [(), ("a.pdf", "b.pdf")]:
        usage = run("askdoc.add", *args, cwd=tmp_path)
        assert usage.returncode == 2
        assert usage.stderr.startswith("usage: python -m askdoc.add <file.pdf>")

    missing = run("askdoc.add", "missing.pdf", cwd=tmp_path)
    assert missing.returncode == 1
    assert missing.stderr.startswith("error: missing.pdf")

    unknown = run("askdoc.store.db", "remove", "missing.pdf", cwd=tmp_path)
    assert unknown.returncode == 1
    assert unknown.stderr == "error: missing.pdf is not saved\n"
