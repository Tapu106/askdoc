# Step 10: Code structure clean-up

File: `src/askdoc/` (several files) · Status: Done

## 1. Requirements 🔒

Make the code easier to change without changing what it does. Each stage gets its shared types and rules from one place, storage stops running the other stages, and the two parts most likely to be swapped (embedding model, LLM) get a small interface so a replacement touches one class.

**Ideas, in plain words**

- **Layers point one way.** Steps run in order: ingest → store → answer. A later stage may use an earlier one, never the reverse, and the code that connects the stages sits in one place per command. Today `store/db.py` `add_file` reads, cuts and embeds the PDF itself, so the storage code has to know how PDFs are read.
- **Interfaces for the parts that change.** The LLM already changed once (Gemini → Ollama). An interface (`Protocol` in Python) says "anything with a `complete(system, prompt)` method is an LLM". The real Ollama class and a test fake both qualify, so the rest of the code does not care which one it gets.
- **One home per rule.** "Not found in the document", the Bengali letter range, text cleanup and the model-mismatch check are each written in two places today. If one copy changes and the other does not, the program disagrees with itself.

**Cases to handle**
1. Adding a PDF gives the same pieces, vectors, log lines and messages as today, through the new add command.
2. Asking gives the same answer, sources, log lines and errors as today.
3. An unchanged, copied, replaced or model-mismatched file behaves as today.
4. Ollama down, no files saved, empty or too-long question: same message and exit code as today.
5. Tests can give a fake embedding model and a fake LLM without patching module globals.

**Requirements**
1. No behavior change. Every command prints the same output and log lines. The current 232 tests keep passing; only their imports and the way they plug in fakes may change, not what they check. The 21 acceptance checks still pass live.
2. New `domain.py` holds what every stage shares: `Page`, `Piece`, `Result`, `Answer`, the "Not found in the document" text, the base error, `is_bengali`, and the text cleanup (NFC, whitespace). Each of these exists once in the code.
3. `store/db.py` only stores: save, load, remove, list. It does not read, cut or embed. Adding a file (steps 1-4) lives in a new `askdoc/add.py`, the same way `main.py` already connects steps 5-8.
4. No stage imports a later stage: `ingest` imports nothing from `store` or `answer`; `store` nothing from `answer`. A test checks this, and requirement 3, by reading each file's imports.
5. An `Embedder` interface and an `LLM` interface. The real BGE-M3 and Ollama classes implement them. `add.py` and `main.py` build the real ones once and pass them down; tests pass fakes.
6. One base error `AskdocError`. `ReadError`, `DbError`, `SearchError`, `AskError` inherit from it, and mistakes in the user's input (empty or too-long question) raise it instead of `ValueError`. The commands catch `AskdocError`.
7. The model-mismatch check is written once and used by both adding and searching.
8. `README.md` and `CLAUDE.md` show the new add command and the layout.

**Decisions for you**
1. **Add command moves** (recommended): `python -m askdoc.store.db add <file.pdf>` becomes `python -m askdoc.add <file.pdf>`; `db remove` and `db list` stay. Other option: keep `db add` working too, which needs a delayed import inside `db.py` to avoid a loop (db → add → db).
2. **Model and LLM passed in** (recommended): the command builds them once and hands them to the functions that need them; the module-level cache `load_model` goes. Other option: keep the cached globals and add the interfaces only for tests.
3. **Include the base error** (requirement 6) (recommended). Small, and lets each command catch one error type.

**Out of scope**
- The debug commands and Markdown reports inside each stage file (`python -m askdoc.ingest.chunk` etc.) stay where they are.
- The tokenizer cache in `chunk.py` (small, same result every time).
- Search speed: every question still loads all vectors from SQLite, fine for a few small PDFs.
- An abstract database interface, a class for every stage, new features.

Approved by user: ✅ 2026-12-21, all 3 decisions as suggested (add command moves to `askdoc.add`, model and LLM passed in, base error included). Work on branch `refactor/step-10-structure`.

## 2. Tests

New: `tests/test_structure.py` (reads the source files, loads no model) and `tests/conftest.py` (a shared `FakeEmbedder`, and the real model created once per run as the `real_embedder` fixture).

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r2_domain_holds_what_every_stage_shares` | R2 | ❌ | ✅ |
| `test_r2_shared_types_defined_once` (Page, Piece, Result, Answer only in `domain.py`) | R2 | ❌ | ✅ |
| `test_r2_r7_shared_rule_written_once` (not-found text, Bengali range, NFC, model message) | R2, R7 | ❌ | ✅ |
| `test_r2_is_bengali_and_normalize` | R2 | ❌ | ✅ |
| `test_r3_db_only_stores`, `test_r3_add_connects_steps_1_to_4` | R3 | ❌ | ✅ |
| `test_r4_no_stage_imports_a_later_stage` (one per stage file) | R4 | ❌ | ✅ |
| `test_r5_real_parts_match_the_interfaces`, `test_r5_c5_fakes_match_the_interfaces_too` | R5, C5 | ❌ | ✅ |
| `test_r5_no_module_level_model_cache`, `test_r5_creating_the_embedder_loads_nothing` | R5 | ❌ | ✅ |
| `test_r6_every_askdoc_error_shares_one_base` | R6 | ❌ | ✅ |
| `test_r7_model_check` | R7 | ❌ | ✅ |
| `test_r8_docs_show_the_new_add_command_and_layout` | R8 | ❌ | ✅ |
| `test_main.py::test_step10_r6_question_mistake_in_loop_continues`; loop stops on `ModelMismatchError` too | R6, C4 | ❌ | ✅ |

Existing tests moved to the new way of plugging in fakes (R1: what they check is unchanged):
- `test_embed`, `test_question`, `test_search`, `test_db`, `test_log`, `test_acceptance`: pass a `FakeEmbedder` or `real_embedder` instead of patching `load_model`, `embed_texts`, `embed_question` or `db.embed_pieces`.
- `test_ask`, `test_log`: pass a fake LLM to `answer()`; Ollama HTTP tests call `OllamaLLM().check()` and `.complete()`.
- `test_main`, `test_log`: `main.main(argv, llm=..., embedder=...)`.
- `test_db`, `test_search`, `test_log`: adding goes through `askdoc.add` (`add_file`, `python -m askdoc.add`); `db` keeps `list` and `remove`.
- Changed on purpose (R6, R7): empty or too-long question raises `AskdocError` (was `ValueError`); another model in the database raises `ModelMismatchError` (was `DbError` when adding, `SearchError` when asking). Messages unchanged.

Red run (2026-12-21): the 9 changed test files fail at import (`askdoc.domain`, `askdoc.add`, `OllamaLLM`, `SentenceEmbedder` don't exist yet). The 4 untouched files (`test_chunk`, `test_read`, `test_report`, `test_show`) pass: 76 tests.

## 3. Game plan 🔒

**Approach:** move code, don't rewrite it. Every function body stays as it is unless the step needs it to change; the changes are where things live and what gets passed in.

```
domain.py  ← ingest/ ← store/ ← answer/        (an arrow means "may import")
              add.py:  read → chunk → embed → db.save      (python -m askdoc.add <file.pdf>)
              main.py: embed question → search → LLM → show (python -m askdoc.main)
```

**New `domain.py`** (imports only the standard library and numpy)
- Moved here unchanged: `Page` and `Verdict` (from `read.py`), `Piece` and `prefix` (from `chunk.py`), `Result` (from `search.py`), `Answer` (from `ask.py`).
- `NOT_FOUND = "Not found in the document"`; `NO_ANSWER = Answer(False, "", ())` (was `ask.NOT_FOUND`).
- `class AskdocError(Exception)`; `class ModelMismatchError(AskdocError)`.
- `is_bengali(ch: str) -> bool` (from `read.py`); `normalize(text: str) -> str`: NFC.
- `check_model(saved: str | None, current: str) -> None`: raises `ModelMismatchError` with today's message.
- `class Embedder(Protocol)`: `name: str`, `loaded: bool`, `max_tokens() -> int`, `embed(texts) -> np.ndarray`.
- `class LLM(Protocol)`: `name: str`, `check() -> None`, `complete(system, prompt) -> str`.
- Both are `@runtime_checkable`. `max_tokens` is a method, not a property, because on Python 3.11 `isinstance` reads every attribute and a property would load the 2 GB model.

**`store/embed.py`**
- `class SentenceEmbedder`: `__init__(name=config.EMBED_MODEL)` loads nothing; the model loads on the first `embed()` or `max_tokens()` call and stays in the object. Replaces `load_model` (the module cache) and `embed_texts`.
- `embed_pieces(pieces, embedder)`, `embed_question(question, embedder)`: same bodies, model passed in; empty or too-long question raises `AskdocError`.

**`store/db.py`** (storage only)
- Keeps `connect`, `remove_file`, `count_pieces`, `list_sources`, `load_pieces`.
- New: `find_by_hash(conn, file_hash) -> str | None`, `saved_model(conn) -> str | None`, `save_file(conn, name, file_hash, model, pieces, vectors) -> bool` (the one-transaction write from `add_file`, returns "replaced"; logs step 4).
- Command keeps `list` and `remove`; `add` moves to `askdoc.add`.

**New `add.py`**
- `Added`, `add_message` move here from `db.py`.
- `add_file(conn, path, embedder) -> Added`: today's steps in today's order: read, hash, skip unchanged or copy, `check_model`, chunk, embed, `db.save_file`.
- `main(argv, embedder=None) -> int`: today's `db add` command with the same output and `--quiet`; builds `SentenceEmbedder()` when none is given.

**`store/search.py`**: `top_pieces(conn, question, embedder)`, `search(conn, question, embedder)`; the model check is `check_model`; the "includes loading the model" note reads `embedder.loaded`.

**`answer/ask.py`**
- `class OllamaLLM`: `name = config.OLLAMA_MODEL`, `check()` (was `check_ollama`), `complete(system, prompt)` (was `call_llm`). The `ollama()` HTTP helper stays.
- `answer(question, results, llm)`; the step 7 line names `llm.name`.
- The debug command (`python -m askdoc.answer.ask`) builds `OllamaLLM` and `SentenceEmbedder` itself.

**`main.py`**: `ask(conn, question, embedder, llm)`; `main(argv=None, llm=None, embedder=None)` builds the real ones when none are given, checks the LLM before anything loads, catches `AskdocError`. The loop stops on `SearchError` and `ModelMismatchError` and goes on after any other `AskdocError`.

**Errors**: `ReadError`, `DbError`, `SearchError`, `AskError` inherit from `AskdocError`.

**Other files**: `read.py`, `chunk.py`, `show.py` import the moved names from `domain`. `README.md` and `CLAUDE.md` get the new add command and layout.

**Settings added to `config.py`**
- None.

**Risks and open questions**
- Many tests move at once. They check the same things, so a failure after the move points at the code, not the test.
- `python -m askdoc.store.db add` stops working; `README.md` is the only place that names it.
- Live run (`ASKDOC_LIVE=1`) is needed to confirm the 21 acceptance checks; the LLM prompt does not change, so the answers should not either.

Approved by user: ✅ 2026-12-21

## 4. Implementation notes

- Built as planned: `domain.py`, `add.py`, `SentenceEmbedder`, `OllamaLLM`, `db.save_file` / `find_by_hash` / `saved_model`; `read`, `chunk`, `show`, `search`, `ask`, `main` import the shared names from `domain`.
- `db` command: its catch-all for model errors became `sqlite3.Error`, since `db` no longer loads a model. Message format unchanged ("error: cannot remove x.pdf: …").
- Added a `shortcut:` note in `search.py`: every question loads all vectors, fine for a few small PDFs.
- End-to-end check in an empty folder: `python -m askdoc.add`, `python -m askdoc.store.db list`, `python -m askdoc.main "What are the library opening hours?"` print the same step lines, answer and sources as before.

## 5. Result

Done 2026-12-21, on branch `refactor/step-10-structure`.

- `ASKDOC_LIVE=1 pytest`: 260 passed (232 before + 26 structure tests + 2 new loop tests), including all 21 live acceptance checks.
- `ruff check` and `ruff format --check`: clean.
- No behavior change: same output, step lines and messages. The add command is now `python -m askdoc.add <file.pdf>`.
