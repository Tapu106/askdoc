"""Show the one-line-per-step log ("step 6  compared with ...") on stderr."""

import logging
import sys


def setup_log(quiet: bool) -> None:
    """Send askdoc's step lines to stderr (hidden when quiet) and silence the model libraries."""
    logger = logging.getLogger("askdoc")
    handler = logging.StreamHandler(sys.stderr)  # the current stderr, so tests can capture it
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.handlers[:] = [handler]  # replace, so a second call doesn't print lines twice
    logger.setLevel(logging.WARNING if quiet else logging.INFO)
    logger.propagate = False

    import transformers  # imported here: loading it takes a second, only commands need this

    transformers.logging.set_verbosity_error()
    transformers.utils.logging.disable_progress_bar()  # the "Loading weights" bar
    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)  # "Could not reach the Hub"


def plural(count: int, word: str) -> str:
    """'1 piece', '2 pieces'."""
    return f"{count} {word}" if count == 1 else f"{count} {word}s"
