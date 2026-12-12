# Progress

Tracks every build step of askdoc. Update this file at the end of each phase.

**Current step:** 2. Cut into pieces, phase 1 (requirements), not started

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
| 1 | Read PDF | `read.py` | ✅ | ✅ | ✅ | ✅ | Done: 18 tests pass, ruff clean ([step file](steps/01-read-pdf.md)) |
| 2 | Cut into pieces | `chunk.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 3 | Embed pieces | `store.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 4 | Save to database | `store.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 5 | Embed question | `store.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 6 | Find closest pieces | `store.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 7 | LLM writes answer | `ask.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 8 | Show answer and sources | `ask.py`, `main.py` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |
| 9 | Acceptance: 11 test questions | `tests/` | ⬜ | ⬜ | ⬜ | ⬜ | Not started |

Legend: ⬜ not started · 🟡 in progress · ✅ done (approved where 🔒)

## Decisions log

Newest first. One line each: date, decision, why.

- 2026-12-12: Test PDFs are committed sample files in `tests/fixtures/` (user's choice), not generated during tests. Reusable by later steps.
- 2026-12-12: Step 1: `read.py` reads one file; legacy font is flagged per page (`LEGACY_FONT`), not a hard stop; 1+ wrongly ordered word means `CHECK`; test PDFs are generated in code.
- 2026-12-12: Accepted in plan doc: SQLite with in-memory search; piece size ~300 tokens; top 5 + tuned threshold; duplicate file skipped, changed file replaced. Embedding item ticked, but BGE-M3 vs multilingual-E5 still to pick in step 3. Still open: LLM provider, Banglish.
- 2026-12-12: Work step by step with phases requirements → tests → game plan → implement. Keeps each step small and reviewed.
- 2026-12-11: Chunking method is recursive, sentence-based splitting, ~300 tokens, one sentence of overlap, `file › heading` prefix. Simple, no extra model; upgrades only when a test fails.
