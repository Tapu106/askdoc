"""Show the one-line-per-step log ("step 6  compared with ...") and error lines on stderr,
colored when stderr is a terminal."""

import logging
import os
import re
import sys
from collections.abc import Mapping
from typing import TextIO

CYAN, YELLOW, RED, RESET = "\033[36m", "\033[33m", "\033[31m", "\033[0m"
STEP = re.compile(r"step \d+")
NOTHING = re.compile(r"skipped|not found|kept 0 of")  # nothing found or skipped: whole line yellow


def use_color(stream: TextIO | None = None, env: Mapping[str, str] | None = None) -> bool:
    """Color only on a terminal, and not when NO_COLOR is set (no-color.org)."""
    stream = sys.stderr if stream is None else stream
    env = os.environ if env is None else env
    return stream.isatty() and not env.get("NO_COLOR")


def colorize(line: str) -> str:
    """Cyan step label, or the whole line yellow when nothing was found or kept."""
    label = STEP.match(line)
    if not label:
        return line
    if NOTHING.search(line):
        return f"{YELLOW}{line}{RESET}"
    return f"{CYAN}{label.group()}{RESET}{line[label.end() :]}"


def error_line(message: str, color: bool) -> str:
    return f"{RED}error:{RESET} {message}" if color else f"error: {message}"


def show_error(message: str) -> None:
    """Every command's error line goes through here, so they all look the same."""
    print(error_line(message, use_color()), file=sys.stderr)


class ColorFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return colorize(super().format(record))


def setup_log(quiet: bool, debug: bool = False) -> None:
    """Send askdoc's step lines to stderr (hidden when quiet, plus debug lines when debug)
    and silence the model libraries."""
    logger = logging.getLogger("askdoc")
    handler = logging.StreamHandler(sys.stderr)  # the current stderr, so tests can capture it
    handler.setFormatter((ColorFormatter if use_color() else logging.Formatter)("%(message)s"))
    logger.handlers[:] = [handler]  # replace, so a second call doesn't print lines twice
    logger.setLevel(logging.WARNING if quiet else logging.DEBUG if debug else logging.INFO)
    logger.propagate = False

    import transformers  # imported here: loading it takes a second, only commands need this

    transformers.logging.set_verbosity_error()
    transformers.utils.logging.disable_progress_bar()  # the "Loading weights" bar
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)  # "Could not reach the Hub"


def plural(count: int, word: str) -> str:
    """'1 piece', '2 pieces'."""
    return f"{count} {word}" if count == 1 else f"{count} {word}s"
