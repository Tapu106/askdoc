# askdoc

A strict question-and-answer chatbot over your own documents. Give it a PDF, ask a question, and it answers using only that document, with file name and page number as proof. If the document does not contain the answer, it says "Not found in the document" instead of guessing.

Learning project, inspired by Google NotebookLM.

## How we work (must follow)

The project is built one step at a time. Progress lives in `PROGRESS.md`. Each step has its own file in `steps/`, copied from `steps/_template.md`.

Every step goes through these phases, in order:

1. **Requirements** 🔒: go through the step's cases and requirements with the user. Write them in the step file. Wait for the user's approval.
2. **Tests**: write pytest tests that cover every requirement and case. Run them and confirm they fail before any code exists.
3. **Game plan** 🔒: write the approach, function signatures, settings and risks in the step file. Stop and wait for the user's explicit approval. No implementation code before that.
4. **Implement**: smallest code that makes the tests pass. Run `pytest` and `ruff check`.
5. **Done**: fill in the step file's result, update `PROGRESS.md` (table, current step, decisions log).

Rules:
- Never skip a phase or a 🔒 approval. Never write implementation code before the game plan is approved.
- If requirements change mid-step, go back to phase 1 for that step.
- Update `PROGRESS.md` at the end of every phase, not only at the end of a step.
- Theory first: explain in plain words before showing code.
- Commit only when the user asks.

## Scope of version 1

- Input: one small PDF (2-3 pages) with English and Bengali text.
- Command line only. No web UI, login or cloud.
- Everything runs locally except one LLM call to write the answer.
- Out of scope: Word and slides, scanned-PDF OCR, multiple users, deployment.

## Pipeline

Add a file (once per file):
1. **Read PDF** (`ingest/read.py`): text per page, page number kept, NFC-normalized.
2. **Cut into pieces** (`ingest/chunk.py`): recursive, sentence-based splitting (`।` `.` `?` `!`), about 300 tokens, one sentence of overlap, `file › heading` prefix on each piece. Never across pages.
3. **Embed pieces** (`store/`): multilingual model (BGE-M3 or multilingual-E5).
4. **Save** (`store/`): local SQLite, pieces with text, page and vector. `add.py` connects steps 1-4.

Ask a question (every time):
5. **Embed question** (`store/`) with the same model.
6. **Find closest pieces** (`store/`): top 5, not-found threshold.
7. **LLM writes answer** (`answer/`) from the retrieved pieces only.
8. **Show answer and sources** (`answer/`, `main.py`): file name and page per source. `main.py` connects steps 5-8.

Paths are inside `src/askdoc/`. Full plan with cases and requirements per step: [AskDoc plan v1](https://claude.ai/artifact/AQf3Noj3vXCzsDbcEGy7dZ).

## Rules the system must follow

- Answers come only from retrieved pieces. No outside knowledge.
- No supporting piece: reply exactly "Not found in the document".
- Every answer cites file name and page.
- Answer in the language of the question. Quote sources in their original language.
- The same embedding model for saving and asking. Changing it means re-embedding everything.

## Bengali notes

- Copy-paste a Bengali line from the PDF first. Garbled output means an old font encoding (Bijoy, SutonnyMJ) or a scanned file.
- A `.` between digits (৩.৫০, 3.50) or in an abbreviation is not a sentence end.
- English-only embedding models fail silently on Bengali.
- Test cross-language search: English question with a Bengali answer, and the reverse.

## Coding conventions

- Code lives in the `src/askdoc/` package, one subfolder per pipeline stage: `ingest/` (steps 1-2), `store/` (3-6), `answer/` (7-8). One job per file. Create a subfolder when its first step starts.
- Shared types (`Page`, `Piece`, `Result`, `Answer`), errors (`AskdocError`), interfaces (`Embedder`, `LLM`) and common rules live in `domain.py`. A stage imports from `domain.py` and earlier stages only, never a later one. `store/db.py` only stores.
- `add.py` (add a file) and `main.py` (ask) are the only places that connect stages. They build the real embedding model and LLM and pass them in; tests pass fakes (`tests/conftest.py`).
- Add a file with `python -m askdoc.add <file.pdf>`, ask with `python -m askdoc.main`. Debug a stage with `python -m askdoc.ingest.chunk <file.pdf>`. `pip install -r requirements.txt` installs the package in editable mode.
- Functions take data in and return data out. No hidden global state.
- Settings (model name, chunk size, database path, threshold) live in `src/askdoc/config.py`.
- Type hints on all functions. Format and lint with `ruff`.
- Keep the page number with every piece of text, always.
- Sample PDFs for tests go in `samples/` (described in `samples/README.md`). `data/` is for the user's own PDFs and is gitignored.

## Commands

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest
ruff check . && ruff format .
```
