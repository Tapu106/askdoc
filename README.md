# askdoc

A strict question-and-answer chatbot over your own PDFs. It answers only from the document, cites file name and page, and says "Not found in the document" when the answer is not there. Works with English and Bengali.

Learning project, inspired by Google NotebookLM.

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

Run instructions for the app will be added once `main.py` does something.
