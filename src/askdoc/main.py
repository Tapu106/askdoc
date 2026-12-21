"""The askdoc command: answer one question, or keep asking until exit.

python -m askdoc.main "How much is the scholarship?"
python -m askdoc.main
"""

import sqlite3
import sys
from pathlib import Path

from askdoc import config
from askdoc.answer.ask import AskError, answer, check_ollama
from askdoc.answer.show import format_answer
from askdoc.log import setup_log
from askdoc.store.db import connect
from askdoc.store.search import SearchError, search

USAGE = 'usage: python -m askdoc.main ["<question>"]'


def ask(conn: sqlite3.Connection, question: str) -> str:
    """Search, let the LLM answer from the kept pieces, return the text to show."""
    results = search(conn, question)
    return format_answer(answer(question, results), results)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    quiet = any(a in ("-q", "--quiet") for a in args)
    args = [a for a in args if a not in ("-q", "--quiet")]
    setup_log(quiet)
    if len(args) > 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        check_ollama()  # before search loads the embedding model
    except AskError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    conn = connect(Path(config.DB_PATH))
    try:
        if args:
            try:
                print(ask(conn, args[0]))
            except (SearchError, AskError, ValueError) as error:
                print(f"error: {error}", file=sys.stderr)
                return 1
            return 0
        return loop(conn)
    finally:
        conn.close()


def loop(conn: sqlite3.Connection) -> int:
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
                print(ask(conn, question))
            except SearchError as error:  # no files saved, model mismatch: asking again won't help
                print(f"error: {error}", file=sys.stderr)
                return 1
            except (AskError, ValueError) as error:
                print(f"error: {error}", file=sys.stderr)
    except KeyboardInterrupt:
        print()
        return 0


if __name__ == "__main__":
    sys.exit(main())
