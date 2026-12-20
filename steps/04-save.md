# Step 4: Save to database

File: `src/askdoc/store/db.py` · Status: Done ✅

## 1. Requirements 🔒

Save every piece with its text, page, heading and vector in one local SQLite file, so a question (steps 5-6) never has to read or embed the PDF again. Adding the same file twice does nothing; adding a changed file replaces its pieces.

**Example.**

```
$ python -m askdoc.store.db add samples/sample_clean.pdf
sample_clean.pdf: saved 3 pieces to data/askdoc.db

$ python -m askdoc.store.db add samples/sample_clean.pdf
sample_clean.pdf: unchanged, skipped

$ python -m askdoc.store.db list
sample_clean.pdf   3 pieces   BAAI/bge-m3   added 2026-12-17 10:42

$ python -m askdoc.store.db remove sample_clean.pdf
sample_clean.pdf: removed 3 pieces
```

Inside `data/askdoc.db`, two tables:

```
sources                                          pieces
id │ name             │ hash     │ model        id │ source_id │ page │ number │ heading     │ text      │ vector
 1 │ sample_clean.pdf │ 9f2c…e1  │ BAAI/bge-m3   1 │ 1         │ 1    │ 1      │ Eligibility │ ন্যূনতম…  │ 4096 bytes
                                                  2 │ 1         │ 1    │ 2      │ Payment     │ বৃত্তির…  │ 4096 bytes
                                                  3 │ 1         │ 3    │ 3      │ Renewal     │ বৃত্তি…   │ 4096 bytes
```

**Cases to handle**
1. New file: read, chunk, embed, then save its source row and all its pieces.
2. Same file added again (same content, same hash): skip it, no embedding, nothing written.
3. Same content under another name (a renamed copy): skip it and say which name it is saved under.
4. Changed file (same name, different hash): remove its old pieces, save the new ones.
5. Crash or error halfway (embedding fails, disk error): the database is left exactly as before. No half-saved file, no lost old pieces.
6. Database was built with another embedding model: refuse to add, nothing written, say a re-embed is needed.
7. Remove a file: its source row and all its pieces go. Removing a name that is not saved: short error.
8. PDF with no readable pages (0 pieces): nothing saved, short error.
9. Unreadable PDF (`ReadError`) or missing file: nothing saved, same short error as the other commands.
10. `data/` folder or database file missing: created on first add.

**Requirements**
1. Two tables. `sources`: id, name, hash (SHA-256 of the file bytes), model name, date added. `pieces`: id, source id, page, piece number, heading, text, vector.
2. Database path set in `config.py`: `data/askdoc.db`. `data/` is already gitignored.
3. Vectors saved as raw float32 bytes (1024 × 4 = 4096 bytes each) and read back exactly, bit for bit.
4. Reading back gives the same `Piece` objects as chunking made (source, page, number, heading, text), so `embed_text` can be rebuilt and a re-embed never needs the PDF.
5. One function reads all saved pieces and their vectors for search (step 6), together with the model name they were made with.
6. Every add and remove is one transaction: all of it is saved, or none.
7. Removing a source removes its pieces (the database does it, not a loop in Python).
8. Commands: `add <file.pdf>`, `remove <name>`, `list`. Usage error exits 2, other errors exit 1 with a one-line `error: ...` on stderr.

**Decisions for you**
1. **Commands: `add`, `remove`, `list`** (recommended). `remove` is needed for case 7, `list` is the only way to see what is saved without opening the file. Fewer: `add` only, and delete `data/askdoc.db` to start over.
2. **File identity: by content hash, then by name** (recommended). Same hash = same file, whatever the name. Same name with a new hash = a changed file. Limit: two different files with the same name from different folders count as one file, the second replaces the first.
3. **Model change: refuse and explain** (recommended). The re-embed command waits until it is needed; requirement 4 keeps it possible. The other option is to build `reembed` now.
4. **Vector format: raw float32 bytes** (recommended). Small, exact, fast to load into numpy. The other option, JSON text, can be read in a database viewer but is about 3 times bigger and slower.

**Out of scope**
- Search and the not-found threshold (step 6).
- A re-embed command, several databases, Postgres or a vector database.
- Watching the `data/` folder for new or deleted PDFs. Files are added and removed by command.
- A Markdown report for this step: the console output is a few lines, and `embed` already writes the per-piece report.

Approved by user: ✅ 2026-12-20, all 4 decisions as suggested (add/remove/list, hash then name, refuse on model change, raw float32 bytes)

## 2. Tests

Test file: `tests/test_db.py`

Most tests use a fake embedder (fast, no model). The command test uses the real model from the cache.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r1_two_tables_with_their_columns` | R1 | ❌ | ✅ |
| `test_r2_database_path_in_config` | R2 | ❌ | ✅ |
| `test_c10_missing_folder_is_created` | C10 | ❌ | ✅ |
| `test_c1_r1_new_file_saved_with_hash_and_model` | C1, R1 | ❌ | ✅ |
| `test_r3_r4_r5_pieces_and_vectors_read_back_exactly` | R3, R4, R5 | ❌ | ✅ |
| `test_r5_empty_database_loads_nothing` | R5 | ❌ | ✅ |
| `test_r5_two_files_load_in_order` | R5 | ❌ | ✅ |
| `test_c2_same_file_again_is_skipped_without_embedding` | C2 | ❌ | ✅ |
| `test_c3_renamed_copy_is_skipped_and_names_the_saved_file` | C3 | ❌ | ✅ |
| `test_c4_changed_file_replaces_its_pieces` | C4 | ❌ | ✅ |
| `test_c5_r6_failure_while_writing_leaves_old_pieces` | C5, R6 | ❌ | ✅ |
| `test_c5_embedding_failure_writes_nothing` | C5 | ❌ | ✅ |
| `test_c6_other_model_in_database_refuses_new_file` | C6 | ❌ | ✅ |
| `test_c8_pdf_without_pieces_saves_nothing` | C8 | ❌ | ✅ |
| `test_c9_unreadable_pdf_saves_nothing` | C9 | ❌ | ✅ |
| `test_c7_r7_remove_takes_its_pieces` | C7, R7 | ❌ | ✅ |
| `test_c7_remove_unknown_name` | C7 | ❌ | ✅ |
| `test_list_sources` | R8 (`list`) | ❌ | ✅ |
| `test_r8_c10_commands_add_list_remove` (real model) | R8, C2, C10 | ❌ | ✅ |
| `test_r8_command_errors` | R8, C9 | ❌ | ✅ |

The crash test (C5) makes SQLite itself fail on the 4th new piece with a trigger, after the old pieces of the changed file would already be deleted. The old pieces must still be there afterwards.

Red run (2026-12-20), against throwaway stubs that were deleted right after: 20 of 20 fail.

## 3. Game plan 🔒

**Approach:** Python's built-in `sqlite3`, no new library. `add_file` does all slow, risky work first (hash, read, chunk, embed), checks, and only then opens one transaction that deletes the old pieces and writes the new ones. `with conn:` commits if the block finishes and rolls back if anything inside it fails. Foreign keys are switched on per connection, so deleting a source deletes its pieces.

```
add_file(path)
  hash = sha256(file bytes)
  same hash saved?          → "unchanged" (same name) or "copy" (other name), stop
  database has other model? → DbError "... re-embed ...", stop
  read → chunk → 0 pieces?  → DbError "no pieces", stop
  embed (can fail, nothing written yet)
  with conn:                  ← one transaction
      delete old source of this name (its pieces go with it)
      insert source row, insert piece rows
  → "saved" or "replaced"
```

**File:** `src/askdoc/store/db.py`

**Schema**
```sql
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, hash TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL, added TEXT NOT NULL);           -- added: "2026-12-20 10:42", local time
CREATE TABLE IF NOT EXISTS pieces (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    page INTEGER NOT NULL, number INTEGER NOT NULL, heading TEXT NOT NULL,
    text TEXT NOT NULL, vector BLOB NOT NULL);
```

**Functions**
- `class DbError(Exception)`: model mismatch, no pieces, name not saved.
- `@dataclass(frozen=True) Added`: `status` (`saved`, `replaced`, `unchanged`, `copy`), `name` (the name it is saved under), `pieces`.
- `@dataclass(frozen=True) Source`: `name`, `pieces`, `model`, `added`.
- `connect(path: Path) -> sqlite3.Connection`: makes the folder, opens the file, turns on foreign keys, creates the tables if missing.
- `add_file(conn, path: Path) -> Added`: as drawn above. `ReadError` from `read_pdf` passes through unchanged.
- `remove_file(conn, name: str) -> int`: deletes the source row in one transaction, returns how many pieces went. Unknown name → `DbError("x.pdf is not saved")`.
- `list_sources(conn) -> list[Source]`: by name, with piece counts.
- `load_pieces(conn) -> tuple[list[Piece], np.ndarray, str | None]`: all pieces in order (source id, then piece number), their vectors as one float32 array of shape (n, 1024), and the model name (`None` when empty). Step 6 calls this.
- Vectors: `vector.astype(np.float32).tobytes()` to save, `np.frombuffer(blob, dtype=np.float32)` to read.
- `main(argv) -> int`: `add <file.pdf>`, `remove <name>`, `list`. Prints the lines shown in the requirements; empty `list` prints `no files saved`. Usage → exit 2. `ReadError`, `DbError`, model load failure → `error: ...`, exit 1. The model is loaded only for `add`, after the PDF is read.
- `embed_pieces` is imported into `db.py` by name, so tests can swap in the fake.

**Settings added to `config.py`**
- `DB_PATH = "data/askdoc.db"` (relative to the folder you run from, like `OUTPUT_DIR`)

**Risks and open questions**
- The `add` command loads the model (a few seconds) even when the file turns out to be unchanged. Fine for v1; a hash check before loading would avoid it.
- The model-mismatch check compares against any stored source. Mixed models can't happen because adding is refused first.
- A file with the same name but from another folder replaces the saved one (decision 2, accepted).
- `added` uses local time, so `list` shows what your clock showed.

Approved by user: ✅ 2026-12-20

## 4. Implementation notes

- Built as planned: `src/askdoc/store/db.py`, `DB_PATH` in `config.py`. No new library.
- One change of order: `add_file` reads the PDF before hashing it, not after. A missing or locked file then gives the same `error: ...` as the other commands instead of a Python file error. Reading is fast; the slow part (embedding) still comes after all checks.
- `list` pads the file names so the columns line up.
- Model download or database errors in the command give `error: cannot add <file>: ...`, exit 1.

## 5. Result

- `pytest`: 87 passed (20 new). The full suite takes about 75 s now, since three command tests each load the model.
- `ruff check`: clean, `ruff format`: clean
- Checked by eye, offline, in a scratch folder:
  - `add` sample_clean (3), sample_long (4), sample_problems (2): saved. `add` sample_clean again: `unchanged, skipped`. A renamed copy: `same content as sample_clean.pdf, already saved, skipped`.
  - `add` sample_locked: `error: sample_locked.pdf: password protected, not supported`, exit 1.
  - `list`, `remove sample_long.pdf` (4 pieces), `remove nope.pdf`: `error: nope.pdf is not saved`, exit 1.
  - `sqlite3` check: every vector is 4096 bytes; page, number, heading and text stored as chunked.
- Library messages (`Loading weights` progress, the offline notice) still print to stderr when the model loads.
