# askdoc

A strict question-and-answer chatbot over your own documents. You give it a PDF, ask a question, and it answers using only that document, with the file name and page number as proof. If the document does not contain the answer, it says so instead of guessing.

Inspired by Google NotebookLM, built as a learning project.

## Scope of version 1

- Input: one small PDF (2-3 pages) with English and Bengali text.
- Interface: command line only. No web UI, no login, no cloud.
- Everything runs locally except, later, one LLM call to write the answer.
- Out of scope for now: Word and slides, scanned-PDF OCR, multiple users, deployment.

## How it works

Two phases. The first runs once per file, the second runs on every question.

**Add a file (once per file)**
1. Read the text of the PDF, keeping the page number with every piece of text.
2. Cut the text into small pieces, like index cards. Split on both `.` and `।` (the Bengali sentence end).
3. Turn each piece into a list of numbers (an embedding) that captures its meaning, using a multilingual model.
4. Save each piece with its text, page number and embedding in a local database.

**Ask a question (every time)**
5. Turn the question into numbers with the same embedding model.
6. Find the few stored pieces closest in meaning to the question.
7. Give only those pieces to an LLM and ask it to answer from them alone.
8. Show the answer with file name and page number for each source.

## Rules the system must follow

- Answers come only from retrieved pieces. No outside knowledge.
- No supporting piece found: reply "not found in the document".
- Every answer cites file name and page.
- Answer in the language of the question. Quote sources in their original language.
- The same embedding model is used for saving and asking. Changing it means re-embedding everything.

## Bengali notes

- Copy-paste a Bengali line from the PDF first. Garbled output means an old font encoding or a scanned file, which needs OCR.
- Use a multilingual embedding model (for example BGE-M3 or multilingual-E5). English-only models fail silently on Bengali.
- Test cross-language search: English question with a Bengali answer, and the reverse.

## Planned layout

Start flat. Add structure only when something starts to hurt.

```
askdoc/
├── main.py            entry point, command line
├── read.py            PDF to text per page
├── chunk.py           text to small pieces
├── store.py           embed, save, search
├── ask.py             question to answer with sources
├── requirements.txt
└── .gitignore
```

## Development workflow

1. Check the PDF by hand: can Bengali text be copied cleanly?
2. Build and check read, then chunk. Compare output with the original by eye.
3. Pick a multilingual embedding model, store pieces, and run search only. No LLM yet.
4. Write about 10 test questions with expected pages:
   - 3 English question, English answer
   - 3 Bengali question, Bengali answer
   - 2 English question, Bengali answer
   - 2 Bengali question, English answer
   - 1 question the document cannot answer
5. Pass means the right piece is retrieved and the right page is cited.
6. Only then add the LLM step that writes the answer.

## Coding conventions

- One job per file. Functions take data in and return data out. No hidden global state.
- Settings (model name, chunk size, database path) live in one place.
- Type hints on all functions. Format with `ruff`.
- Keep the page number with every piece of text, always.
- Refactor when it hurts, not before. No interfaces, containers or frameworks until a real need appears.

## Roadmap (grow only when needed)

1. Now: local command-line app on one PDF.
2. Next: Word and slides, then scanned-PDF OCR.
3. Then: web API around the same core, background ingestion, cloud storage and database.
4. Later: login, frontend, quality evaluation in CI, extras such as summaries.

## Setup

A virtual environment exists in `.venv/`. Dependencies go in `requirements.txt` as they are added. Run instructions will be added here once `main.py` does something.
