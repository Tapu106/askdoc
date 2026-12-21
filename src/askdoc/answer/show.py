"""Turn step 7's answer into the text the user reads: the answer, then its sources."""

import logging
import re

from askdoc import config
from askdoc.answer.ask import Answer
from askdoc.ingest.chunk import split_sentences
from askdoc.log import plural
from askdoc.store.search import NOT_FOUND, Result

log = logging.getLogger(__name__)
MARKER = re.compile(r"\s*\[(\d+)\]")  # a citation like [2], with the space before it
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")  # 2,000 or 3.50
NUMBER_WEIGHT = 3  # numbers are the facts a reader checks, so they outweigh words
BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
EDGE_PUNCTUATION = "।.,:;!?\"'()[]…"


def format_answer(answer: Answer, results: list[Result]) -> str:
    """Answer, blank line, "Sources:", one line per cited page. Unsupported → NOT_FOUND."""
    if not answer.found:
        if results:  # with no pieces, step 7 already said why
            log.info("step 8  not found")
        return NOT_FOUND
    order: list[int] = []
    removed: list[int] = []

    def check(match: re.Match[str]) -> str:
        n = int(match.group(1))
        if 1 <= n <= len(results):
            if n not in order:
                order.append(n)
            return match.group(0)
        removed.append(n)
        return ""  # drop the marker and the space before it

    text = MARKER.sub(check, answer.text)
    order += [n for n in answer.cited if 1 <= n <= len(results) and n not in order]
    if not order:
        log.info("step 8  not found: no citation")
        return NOT_FOUND

    pages: dict[tuple[str, int], list[int]] = {}  # dicts keep insertion order
    for n in order:
        piece = results[n - 1].piece
        pages.setdefault((piece.source, piece.page), []).append(n)
    lines = []
    for numbers in pages.values():
        piece = results[numbers[0] - 1].piece
        texts = [results[n - 1].piece.text for n in numbers]
        cited = best_quote(texts, answer.text)
        place = f"{piece.source}, page {piece.page}"
        if piece.heading:
            place += f" ({piece.heading})"
        lines.append("".join(f"[{n}]" for n in numbers) + f' {place}: "{cited}"')
    lines += [f"(removed citation [{n}]: no such piece)" for n in removed]
    note = f", removed {plural(len(removed), 'citation')}" if removed else ""
    log.info(f"step 8  {plural(len(pages), 'source')}{note}")
    return "\n".join([text, "", "Sources:", *lines])


def best_quote(texts: list[str], answer: str, limit: int = config.QUOTE_CHARS) -> str:
    """The sentence (or two) of the pieces sharing the most numbers and words with the answer.

    Nothing shared → the start of the first piece. Ties → the earlier sentence.
    """
    numbers, words = terms(answer)
    sentences = [sentence for text in texts for sentence in split_sentences(text)]
    scores, shares_number = [], []
    for sentence in sentences:
        found_numbers, found_words = terms(sentence)
        scores.append(NUMBER_WEIGHT * len(found_numbers & numbers) + len(found_words & words))
        shares_number.append(bool(found_numbers & numbers))
    if not sentences or max(scores) == 0:
        return quote(texts[0], limit)
    order = range(len(sentences))
    best = max(order, key=lambda i: scores[i])  # max keeps the first of equal scores
    picked = [best]
    others = [i for i in order if i != best and shares_number[i]]
    if others:
        second = max(others, key=lambda i: scores[i])
        if len(sentences[best]) + len(" … ") + len(sentences[second]) <= limit:
            picked.append(second)
    return quote(" … ".join(sentences[i] for i in sorted(picked)), limit)


def terms(text: str) -> tuple[set[str], set[str]]:
    """(numbers, words) of a text: [n] markers dropped, Bengali digits read as 0-9,
    words of 3+ letters in lower case."""
    numbers: set[str] = set()
    words: set[str] = set()
    for token in MARKER.sub("", text).translate(BENGALI_DIGITS).split():
        token = token.strip(EDGE_PUNCTUATION)
        if NUMBER.fullmatch(token):
            numbers.add(token)
        elif len(token) >= 3:
            words.add(token.lower())
    return numbers, words


def quote(text: str, limit: int = config.QUOTE_CHARS) -> str:
    """The piece text on one line, cut at a word boundary with … when longer than limit."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"
