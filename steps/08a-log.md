# Step 8a: Step-by-step log

Files: `store/db.py`, `store/search.py`, `answer/ask.py`, `main.py` · Status: Done ✅

## 1. Requirements 🔒

While a command runs, print one short line per pipeline step, so you can see in a nutshell what happened, with the same step numbers as the plan. The answer itself stays exactly as step 8 prints it.

**How it works, in plain words.** Each stage writes a line about what it just did (how many pages, pieces, scores, seconds). The lines go to the screen's *error channel* (stderr), the answer to the normal one (stdout). Both show in the terminal, but saving the answer to a file (`> answer.txt`) or a test keeps only the answer.

Asking a question:

```
$ python -m askdoc.main "How much is the hostel seat rent?"
step 7  Ollama ready: qwen3.5:4b
step 5  question embedded with BAAI/bge-m3 (3.1 s, includes loading the model)
step 6  compared with 7 saved pieces: kept 1 of top 5 (best 0.61, threshold 0.55)
step 7  qwen3.5:4b answered from 1 piece (2.4 s)
step 8  1 source
The hostel seat rent is 3,500 taka for a single room or 2,000 taka for a shared room [1].

Sources:
[1] sample_long.pdf, page 1 (Hostel Rules): "…"
```

Nothing relevant:

```
step 6  compared with 7 saved pieces: kept 0 of top 5 (best 0.46, threshold 0.55)
step 7  skipped: no piece to answer from
Not found in the document
```

Adding a file:

```
$ python -m askdoc.store.db add samples/sample_long.pdf
step 1  read sample_long.pdf: 2 pages
step 2  cut into 4 pieces
step 3  embedded 4 pieces with BAAI/bge-m3 (5.2 s)
step 4  saved to data/askdoc.db
sample_long.pdf: saved, 4 pieces
```

**Cases to handle**
1. Question answered: lines for steps 7 (Ollama check), 5, 6, 7 (answer), 8.
2. Search kept nothing: step 6 line shows `kept 0` and the best score; step 7 says skipped; no step 8 line.
3. LLM says not found: step 7 line, then `step 8  not found` (no sources).
4. Citation removed by step 8: the step 8 line says so (`1 source, removed 1 citation`).
5. An error: the lines printed so far stay, so you can see the step it stopped at, then the usual `error: …` line.
6. Loop mode: the lines for each question, then its answer.
7. File unchanged or a copy (`db add` finds the same hash): step 1 line, then the usual message; no embedding, so no step 3 or 4 line.
8. `--quiet` (or `-q`) on `askdoc.main` and `askdoc.store.db add`: no step lines, only the answer or message.

**Requirements**
1. One line per step: `step N  <what happened>`, N being the plan's step number.
2. Lines go to stderr; stdout carries only what it carries today.
3. Slow steps (embedding, LLM) show seconds, one decimal.
4. On by default; `-q`/`--quiet` turns them off.
5. Functions keep returning data as today; the log is extra, and existing tests don't change.
6. Covers `python -m askdoc.main` and `python -m askdoc.store.db add`. The step commands from earlier (`ingest.read`, `ingest.chunk`, `store.embed`, `store.search`, `answer.ask`) stay as they are.

**Decisions for you**
1. **Use Python's built-in `logging`** (recommended): each stage writes `log.info(...)` where it does the work; the command decides whether to show it. No new library. Other option: pass a "print this" function into every stage, more parameters everywhere.
2. **On by default, `--quiet` to hide** (recommended): this is a learning project and you asked to see it. Other option: off by default, `--verbose` to show.
3. **Hide the model library's own noise** (recommended): the `Loading weights: 100%|████|` bar and the "Could not reach the Hub" line each run, so the step lines are readable. The first-time model download progress still shows.
4. **Step numbers from the plan** (recommended), not 1-2-3 per command, so a line points at the step file to read (`step 6` → `steps/06-search.md`).

**Out of scope**
- A log file on disk, timestamps, log levels to choose from.
- Lines for `db remove` and `db list` (they already print one line).
- Logging the full piece texts or the prompt (the step 6 and step 7 commands show those).

Approved by user: ✅ 2026-12-20, all 4 decisions as suggested (built-in logging, on by default with --quiet, hide model library noise, plan step numbers)

## 2. Tests

Test file: `tests/test_log.py`. No model loads: embedding, the LLM and Ollama are fakes. Lines are read with pytest's `caplog`; the stderr and `--quiet` tests use `capsys`.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_c1_r1_r3_add_file_logs_steps_1_to_4` | C1, R1, R3 | ❌ | ✅ |
| `test_c7_unchanged_file_logs_only_step_1` | C7 | ❌ | ✅ |
| `test_c1_r1_search_logs_steps_5_and_6` | C1, R1, R3 | ❌ | ✅ |
| `test_c2_nothing_kept_shows_best_score` | C2 | ❌ | ✅ |
| `test_c1_ollama_check_logged` | C1 | ❌ | ✅ |
| `test_c1_r3_llm_answer_logged_with_seconds` (2 pieces, 1 piece) | C1, R3 | ❌ | ✅ |
| `test_c2_no_pieces_llm_skipped` | C2 | ❌ | ✅ |
| `test_c1_sources_counted` | C1 | ❌ | ✅ |
| `test_c4_removed_citation_counted` | C4 | ❌ | ✅ |
| `test_c3_llm_not_found` (and found without citation) | C3 | ❌ | ✅ |
| `test_c2_nothing_kept_no_step_8_line` | C2 | ✅ (guard: nothing is logged yet) | ✅ |
| `test_r2_r4_lines_go_to_stderr_by_default` | R2, R4 | ❌ | ✅ |
| `test_c8_quiet_shows_nothing` | C8 | ❌ | ✅ |
| `test_setup_twice_prints_once` | R4 | ❌ | ✅ |
| `test_d3_model_library_noise_hidden` | decision 3 | ❌ | ✅ |
| `test_c8_main_quiet_flag` (`-q`, `--quiet`, answer stays on stdout) | C8, R2 | ❌ | ✅ |
| `test_c8_db_add_quiet_flag` (message stays on stdout) | C8, R2 | ❌ | ✅ |

C5 (error after some lines) and C6 (loop) need no own test: lines are written as each step finishes, and the loop calls the same functions.

Red run (2026-12-21), with a throwaway `log.py` stub deleted right after: 16 of 17 fail; the guard test passes, as expected before any logging exists.

## 3. Game plan 🔒

**Approach:** Python's `logging`. Each file that does a step gets `log = logging.getLogger(__name__)` (names like `askdoc.store.search`) and writes one `log.info("step N  …")` when the step finishes. Nothing is shown unless a command turns it on: the two commands call `setup_log(quiet)`, which sends `askdoc` lines to stderr as plain text. Every other command and every test stays silent as today, since Python hides info lines by default.

```
python -m askdoc.main "q"         setup_log(quiet=False) → askdoc lines to stderr
  check_ollama   → step 7  Ollama ready: qwen3.5:4b
  search         → step 5  question embedded with BAAI/bge-m3 (3.1 s, includes loading the model)
                 → step 6  compared with 7 saved pieces: kept 1 of top 5 (best 0.61, threshold 0.55)
  answer         → step 7  qwen3.5:4b answered from 1 piece (2.4 s)   or   step 7  skipped: …
  format_answer  → step 8  1 source[, removed 1 citation]   or   step 8  not found[: no citation]
  print(answer)  → stdout
```

**Files**
- New `src/askdoc/log.py`: `setup_log(quiet: bool) -> None`.
- `store/db.py`: steps 1-4 in `add_file`; `-q`/`--quiet` in `main` (add only).
- `store/search.py`: steps 5-6 in `top_pieces`.
- `answer/ask.py`: step 7 in `check_ollama` and `answer`.
- `answer/show.py`: step 8 in `format_answer`.
- `main.py`: `-q`/`--quiet`, calls `setup_log`.
- `README.md`: one line on the log and `--quiet`.

**Functions**
- `setup_log(quiet: bool) -> None`: the `askdoc` logger gets exactly one handler (old ones removed, so calling it twice doesn't double lines) writing `%(message)s` to the current stderr; level INFO, or WARNING when quiet; `propagate` off so lines aren't printed twice. Then quiets the model libraries: `transformers.logging.set_verbosity_error()`, `transformers.utils.logging.disable_progress_bar()` (the `Loading weights` bar) and the `huggingface_hub` logger to ERROR (the "Could not reach the Hub" line). Download bars come from `huggingface_hub`'s own progress bars, which stay on.
- `add_file`: after `read_pdf` → `step 1  read <name>: N pages` ("page" when 1); after `chunk_pages` → `step 2  cut into N pieces`; around `embed_pieces` → `step 3  embedded N pieces with <model> (t s)`; after the transaction → `step 4  saved N pieces to <database file name>`. Unchanged or copy returns after step 1, as today.
- `top_pieces`: times `embed_question` → `step 5  question embedded with <model> (t s)`, adding `, includes loading the model` when `load_model` hadn't loaded yet (its cache is empty). Then `step 6  compared with N saved pieces: kept K of top T (best b, threshold h)`, T = pieces looked at (5, or fewer if fewer are saved), K = how many of those pass the threshold.
- `check_ollama`: at the end → `step 7  Ollama ready: <model>`.
- `answer`: no pieces → `step 7  skipped: no piece to answer from`; else times `call_llm` → `step 7  <model> answered from N piece(s) (t s)`.
- `format_answer`: `step 8  N source(s)` plus `, removed M citation(s)`; LLM said not found → `step 8  not found` (only when there were pieces; with none, step 7 already said why); found but no citation → `step 8  not found: no citation`.
- `main.main` and `db.main`: remove `-q`/`--quiet` from the arguments wherever it is, then the usual argument checks; `setup_log(quiet)` before any work.
- A small helper for "N piece/pieces" lives where it's used; no shared formatting module.

**Settings added to `config.py`**
- None.

**Risks and open questions**
- `transformers` / `huggingface_hub` settings are global to the process: the earlier step commands that don't call `setup_log` keep today's output.
- Timing uses `time.perf_counter()`; numbers vary run to run, so tests only check the format.
- The step 6 line repeats the threshold check that `search` does (one comparison), so `search` itself stays a one-line filter.

Approved by user: ✅ 2026-12-21

## 4. Implementation notes

- Built as planned: `log.py` (`setup_log`, plus `plural` for "1 piece / 2 pieces", used by 4 files, so it lives there instead of being copied), step lines in `db.py`, `search.py`, `ask.py`, `show.py`, `-q`/`--quiet` in `main.py` and `db.py`.
- **Bug found by running the real command:** `python -m askdoc.store.db add` showed no step lines. Run as a command, a module's `__name__` is `"__main__"`, so `getLogger(__name__)` was outside `askdoc` and `setup_log` didn't show it. The tests import the module, so they missed it. Fixed by naming the logger `"askdoc.store.db"` in `db.py`; the other modules are always imported by `askdoc.main`, never run as it.
- **One existing test changed** (against R5): `test_c9_loop_continues_after_a_question_error` in `tests/test_main.py` checks that stderr holds exactly the error line; now the step 8 line is there too. It runs with `-q` now, which keeps what it tests (the loop goes on after an error).
- The usage text of `askdoc.main` doesn't mention `-q`, since a step 8 test checks it word for word; the README does.

## 5. Result

- `pytest`: 193 passed with `ASKDOC_LIVE=1` (17 new); 189 passed, 4 skipped without it
- `ruff check`: clean, `ruff format`: clean
- Real runs:

```
$ python -m askdoc.store.db add samples/sample_long.pdf      (fresh database)
step 1  read sample_long.pdf: 2 pages
step 2  cut into 4 pieces
step 3  embedded 4 pieces with BAAI/bge-m3 (5.3 s)
step 4  saved 4 pieces to askdoc.db
sample_long.pdf: saved 4 pieces to data/askdoc.db

$ python -m askdoc.store.db add samples/sample_long.pdf      (again)
step 1  read sample_long.pdf: 2 pages
sample_long.pdf: unchanged, skipped

$ python -m askdoc.main "How much is the hostel seat rent?"
step 7  Ollama ready: qwen3.5:4b
step 5  question embedded with BAAI/bge-m3 (5.3 s, includes loading the model)
step 6  compared with 7 saved pieces: kept 2 of top 5 (best 0.68, threshold 0.55)
step 7  qwen3.5:4b answered from 2 pieces (5.0 s)
step 8  1 source
The hostel seat rent is 3,500 taka for a single room or 2,000 taka for a shared room [1].

Sources:
[1] sample_long.pdf, page 1 (Hostel Rules): "হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা। …"

$ python -m askdoc.main "Is there a swimming pool?"
step 7  Ollama ready: qwen3.5:4b
step 5  question embedded with BAAI/bge-m3 (5.0 s, includes loading the model)
step 6  compared with 7 saved pieces: kept 0 of top 5 (best 0.46, threshold 0.55)
step 7  skipped: no piece to answer from
Not found in the document

$ python -m askdoc.main -q "Is there a swimming pool?"
Not found in the document
```

The `Loading weights` bar and "Could not reach the Hub" line no longer show. The log also shows where time goes: about 5 s loading the embedding model, about 5 s for the local LLM.
