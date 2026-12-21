"""The askdoc command: answer one question, or keep asking until exit.

python -m askdoc.main "How much is the scholarship?"
python -m askdoc.main
"""

import sqlite3
import sys
from pathlib import Path

from askdoc import config
from askdoc.answer.ask import OllamaLLM, answer
from askdoc.answer.show import format_answer
from askdoc.domain import LLM, AskdocError, Embedder, ModelMismatchError
from askdoc.log import setup_log
from askdoc.store.db import connect
from askdoc.store.embed import SentenceEmbedder
from askdoc.store.search import SearchError, search

USAGE = 'usage: python -m askdoc.main ["<question>"]'


def ask(conn: sqlite3.Connection, question: str, embedder: Embedder, llm: LLM) -> str:
    """Search, let the LLM answer from the kept pieces, return the text to show."""
    results = search(conn, question, embedder)
    return format_answer(answer(question, results, llm), results)


def main(
    argv: list[str] | None = None, llm: LLM | None = None, embedder: Embedder | None = None
) -> int:
    """The real model and LLM unless others are given (tests give fakes)."""
    args = sys.argv[1:] if argv is None else argv
    quiet = any(a in ("-q", "--quiet") for a in args)
    args = [a for a in args if a not in ("-q", "--quiet")]
    setup_log(quiet)
    if len(args) > 1:
        print(USAGE, file=sys.stderr)
        return 2
    llm = llm or OllamaLLM()
    try:
        llm.check()  # before search loads the embedding model
    except AskdocError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    embedder = embedder or SentenceEmbedder()  # loads on the first question
    conn = connect(Path(config.DB_PATH))
    try:
        if args:
            try:
                print(ask(conn, args[0], embedder, llm))
            except AskdocError as error:
                print(f"error: {error}", file=sys.stderr)
                return 1
            return 0
        return loop(conn, embedder, llm)
    finally:
        conn.close()


def loop(conn: sqlite3.Connection, embedder: Embedder, llm: LLM) -> int:
    """Ask until exit, quit, Ctrl-D or Ctrl-C. Database problems stop it; others don't."""
    print("askdoc: ask about your saved PDFs (exit to stop)")
    try:
        while True:
            try:
                question = input("> ").strip()
            except EOFError:
                print()
                return 0
            if not question:
                continue
            if question.lower() in ("exit", "quit"):
                return 0
            try:
                print(ask(conn, question, embedder, llm))
            except (SearchError, ModelMismatchError) as error:  # asking again won't help
                print(f"error: {error}", file=sys.stderr)
                return 1
            except AskdocError as error:
                print(f"error: {error}", file=sys.stderr)
    except KeyboardInterrupt:
        print()
        return 0


if __name__ == "__main__":
    sys.exit(main())
