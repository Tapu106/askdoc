# askdoc

A strict question-and-answer chatbot over your own PDFs. It answers only from the document, cites file name and page, and says "Not found in the document" when the answer is not there. Works with English and Bengali.

Learning project, inspired by Google NotebookLM.

## How it works

```mermaid
flowchart LR
    subgraph add["Add a file (once per file)"]
        direction LR
        R["1. Read PDF<br/>text per page"] --> C["2. Cut into pieces<br/>~300 tokens"]
        C --> E["3. Embed pieces<br/>BGE-M3"] --> S[("4. Save<br/>SQLite")]
    end
    subgraph ask["Ask a question (every time)"]
        direction LR
        Q["5. Embed question<br/>same BGE-M3"] --> F["6. Search<br/>top 5, score ≥ 0.40"]
        F --> L["7. LLM answers<br/>local Ollama, qwen3.5:4b"] --> A["8. Show answer<br/>with file and page"]
    end
    S --> F
    F -. nothing kept .-> N["Not found in the document"]
    L -. found: false .-> N
```

- The LLM sees only the kept pieces and must cite them by number; code checks the reply.
- The code picks the answer language from the question (any Bengali letter means Bengali) and tells the LLM.
- Everything runs on your computer.

## Status

Built step by step. See [PROGRESS.md](PROGRESS.md) for where things stand and [steps/](steps/) for each step's requirements, tests and plan.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

## Run tests

```bash
pytest
```

## Try the steps built so far

```bash
python -m askdoc.ingest.read samples/sample_clean.pdf    # step 1: text per page
python -m askdoc.ingest.chunk samples/sample_long.pdf    # step 2: pieces
python -m askdoc.store.embed samples/sample_long.pdf     # step 3: vectors + similarity table
python -m askdoc.add samples/sample_long.pdf             # steps 1-4: add a file to data/askdoc.db
python -m askdoc.store.db list                           # step 4: saved files (also: remove <name>)
python -m askdoc.store.search "বৃত্তি কত টাকা মাসে?"        # step 6: closest saved pieces, no LLM
python -m askdoc.answer.ask "বৃত্তি কত টাকা মাসে?"          # step 7: raw LLM result (found, cited), for debugging
python -m askdoc.main "বৃত্তি কত টাকা মাসে?"                # step 8: answer with sources
python -m askdoc.main                                    # step 8: keep asking until exit
```

`askdoc.main` and `askdoc.add` print one line per pipeline step (`step 6  compared with 7 saved pieces: kept 2 of top 5 …`) to stderr, so you can follow what happens. Add `-q` or `--quiet` to see only the answer. The step 7 line shows the LLM's token counts (`900 tokens in, 33 out`); add `--debug` to `askdoc.main` or `askdoc.answer.ask` to also see the LLM's raw reply before askdoc formats it.

The first embed run downloads the BGE-M3 model (about 4.3 GB in `~/.cache/huggingface`) once.

Step 7 needs [Ollama](https://ollama.com) running with the answer model: `ollama pull qwen3.5:4b` (3.4 GB), then `ollama serve` if it isn't already running. Nothing leaves your computer.

Each command prints a one-line summary and writes a readable Markdown report to `output/` (for example `output/sample_long.chunks.md`). Run them from the project root.

Code is in `src/askdoc/`, sample PDFs in `samples/`:

```
domain.py   shared types, errors, interfaces (Embedder, LLM), common rules
ingest/     read.py, chunk.py         steps 1-2
store/      embed.py, db.py, search.py steps 3-6
answer/     ask.py, show.py           steps 7-8
add.py      adds a file: steps 1-4
main.py     asks a question: steps 5-8
```

A stage may import from `domain.py` and earlier stages only. `add.py` and `main.py` build the real embedding model and LLM and pass them in, so tests can pass fakes.
