# Progress

Tracks every build step of askdoc. Update this file at the end of each phase.

**Current step:** none. Steps 10, 11 and 12 done on branch `refactor/step-10-structure`, not merged yet (11 and 12 not committed)

## Phases per step

Each step goes through these phases in order. A phase with 🔒 needs the user's explicit approval before the next phase starts.

1. **Requirements** 🔒: walk through the step's cases and requirements, agree on them.
2. **Tests**: write pytest tests for every requirement and case. Run them: they must fail, since nothing is built yet.
3. **Game plan** 🔒: write the plan in the step file. The user reviews it before any code is written.
4. **Implement**: write the smallest code that makes the tests pass. Run `pytest` and `ruff`.
5. **Done**: record results in the step file, update this table.

## Steps

| # | Step | File | Requirements | Tests | Game plan | Implemented | Status |
|---|------|------|:---:|:---:|:---:|:---:|---|
| 0 | Project setup | `PROGRESS.md`, `CLAUDE.md` | n/a | n/a | n/a | ✅ | Done |
| 1 | Read PDF | `ingest/read.py` | ✅ | ✅ | ✅ | ✅ | Done: 18 tests pass, ruff clean ([step file](steps/01-read-pdf.md)) |
| 2 | Cut into pieces | `ingest/chunk.py` | ✅ | ✅ | ✅ | ✅ | Done: 25 tests pass (43 total), ruff clean ([step file](steps/02-chunk.md)) |
| 2a | Readable report file | `ingest/read.py`, `ingest/chunk.py` | ✅ | ✅ | ✅ | ✅ | Done: 10 new tests (53 total), ruff clean ([step file](steps/02a-report.md)) |
| 3 | Embed pieces | `store/embed.py` | ✅ | ✅ | ✅ | ✅ | Done: 14 tests pass (67 total), ruff clean ([step file](steps/03-embed.md)) |
| 4 | Save to database | `store/db.py` | ✅ | ✅ | ✅ | ✅ | Done: 20 tests pass (87 total), ruff clean ([step file](steps/04-save.md)) |
| 5 | Embed question | `store/embed.py` | ✅ | ✅ | ✅ | ✅ | Done: 16 tests pass (103 total), ruff clean ([step file](steps/05-question.md)) |
| 6 | Find closest pieces | `store/search.py` | ✅ | ✅ | ✅ | ✅ | Done: 23 tests pass (126 total), ruff clean ([step file](steps/06-search.md)) |
| 7 | LLM writes answer | `answer/ask.py` | ✅ | ✅ | ✅ | ✅ | Done: 22 tests + 4 live pass (152 total), ruff clean, local qwen3.5:4b via Ollama ([step file](steps/07-answer.md)) |
| 8 | Show answer and sources | `answer/`, `main.py` | ✅ | ✅ | ✅ | ✅ | Done: 24 tests pass (176 total), ruff clean, `python -m askdoc.main` ([step file](steps/08-show.md)) |
| 8a | Step-by-step log | `store/`, `answer/`, `main.py` | ✅ | ✅ | ✅ | ✅ | Done: 17 tests pass (193 total), ruff clean, `--quiet` to hide ([step file](steps/08a-log.md)) |
| 8b | Quote the supporting sentence | `answer/show.py` | ✅ | ✅ | ✅ | ✅ | Done: 12 tests pass (204 total), ruff clean ([step file](steps/08b-quote.md)) |
| 9 | Acceptance: 11 test questions | `tests/test_acceptance.py` | ✅ | ✅ | ✅ | ✅ | 21 of 21 pass after step 9a ([step file](steps/09-acceptance.md)) |
| 9a | Answer in the question's language | `answer/ask.py` | ✅ | ✅ | ✅ | ✅ | 232 pass; q8 answers in English, q9 says দুপুর ৪টা (accepted) ([step file](steps/09a-language.md)) |
| 10 | Code structure clean-up | `domain.py`, `add.py`, `store/`, `answer/` | ✅ | ✅ | ✅ | ✅ | Done: 260 pass incl. 21 live acceptance, ruff clean; add command is `python -m askdoc.add` ([step file](steps/10-structure.md)) |
| 11 | Colored step log | `log.py`, command `main`s | ✅ | ✅ | ✅ | ✅ | Done: 284 pass incl. 21 live acceptance, ruff clean; colors only on a terminal, `NO_COLOR` turns them off ([step file](steps/11-color-log.md)) |
| 12 | LLM debug lines (raw reply, token counts) | `answer/ask.py`, `log.py`, `main.py` | ✅ | ✅ | ✅ | ✅ | Done: 303 pass incl. 21 live acceptance, ruff clean; token counts on step 7, raw reply with `--debug` ([step file](steps/12-llm-debug.md)) |

Legend: ⬜ not started · 🟡 in progress · ✅ done (approved where 🔒)

## Decisions log

Newest first. One line each: date, decision, why.

File paths in the table are inside `src/askdoc/`.

- 2026-12-24: Step 12 done: the LLM returns a `Reply` (text + input/output token counts from Ollama). Step 7 line always shows the counts; `--debug` adds the raw reply line. A broken reply still stops with an error, after its raw line is logged.
- 2026-12-23: Step 11 done: step lines and errors colored on a terminal (cyan step label, yellow nothing-found lines, red `error:`); off for files, pipes, tests and `NO_COLOR`. Every command prints errors through `log.show_error`.
- 2026-12-21: Step 10 done: shared types, errors, interfaces and rules in `domain.py`; `add.py` and `main.py` are the only places that connect stages and pass in the model and LLM; `db.py` only stores; one base error `AskdocError`. No behavior change; add command moved to `python -m askdoc.add`.
- 2026-12-21: Step 9 done, version 1 done: all 11 acceptance questions pass live with qwen3.5:4b (21 of 21 checks). No pipeline code in step 9; its fixes are step 9a.
- 2026-12-21: Step 9a done: code picks the answer language from the question (any Bengali letter → Bengali) and names it on the prompt's last line; a time rule maps am/pm to সকাল/দুপুর/বিকাল/সন্ধ্যা/রাত. Time rule kept with দুপুর (user's choice); question 9's check accepts দুপুর ৪টা for 4 pm, still catches সকাল.

- 2026-12-21: Step 9 first run: search finds every expected page at #1; 20 of 21 checks pass. Question 8 (English question, Bengali fact) gets a Bengali answer. Question 11 scores 0.57, above the lowest real answer (0.54), so the threshold stays at 0.40 and the LLM decides not-found.
- 2026-12-21: Added step 8b: quotes showed the start of a piece (curfew rule) instead of the line the answer used (rent). User asked to fix it before step 9.
- 2026-12-21: `SEARCH_THRESHOLD` lowered from 0.55 to 0.40 (user's choice). Tests now read it from `config.py` instead of repeating 0.55. Close-topic questions not in the PDF ("swimming pool", best 0.46) now pass search and reach the LLM, which says not found; that case was dropped from the search-only test. Step 9 re-checks the value on the 11 questions.
- 2026-12-20: Added step 8a (step-by-step log) at the user's request, before step 9.
- 2026-12-20: Step 7 LLM switched from Gemini to local Ollama (qwen3.5:4b). Gemini free tier was built and tested: 3.8/3.7 Flash returned 503 overloaded, 3.6 Flash took 20-60 s and timed out. Step 7 back to phase 1.
- 2026-12-20: Step 7 LLM: Gemini API free tier with the user's key (no paid Claude tier). Local Ollama (qwen3.5:4b) was tested as a free offline option and kept as a fallback, not built.
- 2026-12-20: Step 6 done. `search` returns the top 5 pieces scoring ≥ 0.55, checked against the database (empty, wrong model) before loading the model; `python -m askdoc.store.search "<question>"` shows the top 5 marked pass/below.
- 2026-12-20: Step 6: top 5, each piece must score ≥ 0.55 (measured: answers 0.61-0.77, close-topic non-answers 0.45-0.46, unrelated 0.25-0.34); overlapping pieces both kept; search-only command shows all top 5 marked. Threshold retuned in step 9.
- 2026-12-20: Step 5 done. `embed_question` cleans (NFC, spaces), refuses empty or over-300-token questions, and reuses `embed_texts`, so questions and pieces share model and normalizing.
- 2026-12-20: Step 5: `embed_question` goes in `store/embed.py`; questions over 300 tokens are refused, not trimmed; Banglish out of scope for v1 (measured: scores like an unrelated question); no command, step 6 adds search-only.
- 2026-12-20: Step 4 done. `python -m askdoc.store.db add|remove|list` saves to `data/askdoc.db` with plain `sqlite3`; writes happen in one transaction after embedding, so a failure never loses old pieces.
- 2026-12-20: Step 4: commands `add`, `remove`, `list`; a file is known by content hash first, then by name; a database made with another model refuses new files; vectors saved as raw float32 bytes; heading column added so a re-embed never needs the PDF.
- 2026-12-17: Step 3 done. Model cache is 4.3 GB (transformers adds a safetensors copy). Cross-language check passes: translation pairs score 0.80-0.92, unrelated 0.42-0.49.
- 2026-12-17: Step 3: embedding model BAAI/bge-m3 (best Bengali, no prefixes, same tokenizer as chunking), library sentence-transformers, embed report includes a piece-by-piece similarity table. Vectors stay in memory; step 4 saves them.

- 2026-12-12: Step 2a: commands write a Markdown report to `output/` (gitignored) on every run; console shows only a summary and the path.
- 2026-12-12: Code moved to the `src/askdoc/` package, one subfolder per pipeline stage (`ingest/`, `store/`, `answer/`); sample PDFs moved to top-level `samples/` (user's choice). The package installs in editable mode from `requirements.txt`. This also ends the `chunk` name clash.
- 2026-12-12: Step 2 done. Kept the name `chunk.py` despite the clash with the built-in `chunk` module (ruff setting added; Python 3.13 drops that module). Found: PyMuPDF loses some Bengali letters from Chrome-printed PDFs while the page still says `OK` (step 1 issue, open).
- 2026-12-12: Step 2: skip `LEGACY_FONT` pages; count tokens with the XLM-RoBERTa tokenizer (shared by BGE-M3 and multilingual-E5, so the model pick can wait); one heading level, carried across pages; add `sample_long.pdf` fixture.
- 2026-12-12: Test PDFs are committed sample files in `tests/fixtures/` (user's choice), not generated during tests. Reusable by later steps.
- 2026-12-12: Step 1: `read.py` reads one file; legacy font is flagged per page (`LEGACY_FONT`), not a hard stop; 1+ wrongly ordered word means `CHECK`; test PDFs are generated in code.
- 2026-12-12: Accepted in plan doc: SQLite with in-memory search; piece size ~300 tokens; top 5 + tuned threshold; duplicate file skipped, changed file replaced. Embedding item ticked, but BGE-M3 vs multilingual-E5 still to pick in step 3. Still open: LLM provider, Banglish.
- 2026-12-12: Work step by step with phases requirements → tests → game plan → implement. Keeps each step small and reviewed.
- 2026-12-11: Chunking method is recursive, sentence-based splitting, ~300 tokens, one sentence of overlap, `file › heading` prefix. Simple, no extra model; upgrades only when a test fails.
