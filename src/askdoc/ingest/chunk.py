"""Cut pages into small pieces of a few sentences, each knowing its file, page and heading."""

import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from tokenizers import Tokenizer

from askdoc import config
from askdoc.ingest.read import Page, ReadError, read_pdf
from askdoc.report import code_block, table_cell, write_report

SKIP_VERDICTS = frozenset({"EMPTY", "LEGACY_FONT"})
MAX_HEADING_WORDS = 8
HEADING_END_MARKS = tuple("।.?!:;,")
BULLETS = tuple("•◦▪‣-*")
ABBREVIATIONS = frozenset({"Dr.", "Mr.", "Mrs.", "Ms.", "Prof.", "e.g.", "i.e.", "vs.", "No."})
# A sentence ends at । ? ! or . followed by a space. A decimal like 3.50 has no space after the dot.
SENTENCE_BREAK = re.compile(r"(?<=[।?!.])\s+")

Fits = Callable[[str], bool]


@dataclass(frozen=True)
class Piece:
    source: str  # file name only
    page: int
    number: int  # 1-based, across the whole file
    heading: str  # "" when no heading has been seen yet
    text: str  # clean text, used for quoting

    @property
    def embed_text(self) -> str:
        return prefix(self.source, self.heading) + self.text


def prefix(source: str, heading: str) -> str:
    return f"{source} › {heading}: " if heading else f"{source}: "


def chunk_pages(pages: list[Page], max_tokens: int = config.CHUNK_MAX_TOKENS) -> list[Piece]:
    """Cut pages into pieces, in reading order. Skips EMPTY and LEGACY_FONT pages."""
    pieces: list[Piece] = []
    heading = ""  # carried across pages until the next heading

    def add_section(page: Page, parts: list[str]) -> None:
        if not parts:
            return

        def fits(text: str) -> bool:
            return count_tokens(prefix(page.source, heading) + text) <= max_tokens

        for text in pack(to_blocks(parts, fits), fits, config.CHUNK_OVERLAP_SENTENCES):
            pieces.append(Piece(page.source, page.number, len(pieces) + 1, heading, text))

    for page in pages:
        if page.verdict in SKIP_VERDICTS:
            continue
        section: list[str] = []
        for kind, text in parse_lines(page.text):
            if kind == "heading":
                add_section(page, section)
                section, heading = [], text
            else:
                section.append(text)
        add_section(page, section)
    return pieces


def parse_lines(text: str) -> list[tuple[str, str]]:
    """Label the page's lines as headings, paragraphs and list items, in order."""
    parts: list[tuple[str, str]] = []
    paragraph: list[str] = []

    def end_paragraph() -> None:
        if paragraph:
            parts.append(("paragraph", " ".join(paragraph)))
            paragraph.clear()

    for line in text.split("\n"):
        words = line.split()
        if not words:
            end_paragraph()
            continue
        clean = " ".join(words)
        if line[0].isspace() or clean.startswith(BULLETS):  # PDF list items come out indented
            end_paragraph()
            parts.append(("item", clean.lstrip("".join(BULLETS)).strip()))
        elif len(words) <= MAX_HEADING_WORDS and not clean.endswith(HEADING_END_MARKS):
            end_paragraph()
            parts.append(("heading", clean))
        else:
            paragraph.append(clean)
    end_paragraph()
    return parts


def to_blocks(parts: list[str], fits: Fits) -> list[tuple[str, bool]]:
    """Turn each part into blocks that fit the limit. Each block is (text, starts_new_line).

    Only the first block of a part starts a new line; the rest continue it.
    """
    blocks: list[tuple[str, bool]] = []
    for part in parts:
        for index, text in enumerate(split_to_fit(part, fits)):
            starts_new_line = index == 0
            blocks.append((text, starts_new_line))
    return blocks


def split_to_fit(part: str, fits: Fits) -> list[str]:
    """Keep the part whole if it fits; else cut into sentences, then long ones into word runs."""
    if fits(part):
        return [part]
    texts: list[str] = []
    for sentence in split_sentences(part):
        texts += [sentence] if fits(sentence) else word_runs(sentence, fits)
    return texts


def word_runs(sentence: str, fits: Fits) -> list[str]:
    """Split a too-long sentence between words. A single word over the limit stays whole."""
    runs: list[str] = []
    run: list[str] = []
    for word in sentence.split(" "):
        if run and not fits(" ".join([*run, word])):
            runs.append(" ".join(run))
            run = []
        run.append(word)
    if run:
        runs.append(" ".join(run))
    return runs


def pack(blocks: list[tuple[str, bool]], fits: Fits, overlap: int) -> list[str]:
    """Fill pieces with blocks up to the limit. Each next piece starts with the overlap."""
    texts: list[str] = []
    current = ""
    for block, new_line in blocks:
        joined = join(current, block, new_line)
        if not current or fits(joined):
            current = joined
            continue
        texts.append(current)
        current = block
        if overlap:
            last = " ".join(split_sentences(texts[-1])[-overlap:])
            repeated = join(last, block, new_line)
            if fits(repeated):  # skip the overlap when it would push the piece over the limit
                current = repeated
    if current:
        texts.append(current)
    return texts


def join(text: str, block: str, new_line: bool) -> str:
    if not text:
        return block
    return text + ("\n" if new_line else " ") + block


def split_sentences(text: str) -> list[str]:
    """Split at line breaks and at sentence ends, keeping decimals and abbreviations whole."""
    sentences: list[str] = []
    for line in text.split("\n"):
        line_sentences: list[str] = []
        for part in SENTENCE_BREAK.split(" ".join(line.split())):
            if line_sentences and line_sentences[-1].rsplit(" ", 1)[-1] in ABBREVIATIONS:
                line_sentences[-1] += " " + part
            elif part:
                line_sentences.append(part)
        sentences += line_sentences
    return sentences


@cache
def load_tokenizer() -> Tokenizer:
    """Load the tokenizer once; the first call downloads it (about 17 MB) and caches it."""
    return Tokenizer.from_pretrained(config.TOKENIZER_NAME)


def count_tokens(text: str) -> int:
    return len(load_tokenizer().encode(text, add_special_tokens=False).ids)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m askdoc.ingest.chunk <file.pdf>", file=sys.stderr)
        return 2
    try:
        pages = read_pdf(Path(args[0]))
    except ReadError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    try:
        load_tokenizer()
    except Exception as error:  # download or cache problems, several error types
        print(f"error: cannot load tokenizer {config.TOKENIZER_NAME}: {error}", file=sys.stderr)
        return 1

    pieces = chunk_pages(pages)
    path = write_report(pages[0].source, "chunks", pieces_report(pages, pieces))
    print(summary(pages, pieces))
    print(f"report: {path.as_posix()}")
    return 0


def summary(pages: list[Page], pieces: list[Piece]) -> str:
    skipped = sum(page.verdict in SKIP_VERDICTS for page in pages)
    return f"{pages[0].source}: {len(pages)} pages, {len(pieces)} pieces, {skipped} skipped"


def pieces_report(pages: list[Page], pieces: list[Piece]) -> str:
    """Markdown report: a table of all pieces, skipped pages, then each piece's text."""
    tokens = [count_tokens(piece.embed_text) for piece in pieces]
    lines = [
        f"# {pages[0].source}: pieces",
        "",
        summary(pages, pieces),
        "",
        "| Piece | Page | Heading | Tokens |",
        "|---:|---:|---|---:|",
    ]
    for piece, count in zip(pieces, tokens, strict=True):
        heading = table_cell(piece.heading or "(none)")
        lines.append(f"| {piece.number} | {piece.page} | {heading} | {count} |")

    skipped = [page for page in pages if page.verdict in SKIP_VERDICTS]
    if skipped:
        lines += ["", "## Skipped pages", "", "| Page | Verdict | Note |", "|---:|---|---|"]
        lines += [f"| {p.number} | {p.verdict} | {table_cell(p.note)} |" for p in skipped]
    else:
        lines += ["", "Skipped pages: none"]

    for piece, count in zip(pieces, tokens, strict=True):
        heading = piece.heading or "(no heading)"
        lines += ["", f"## Piece {piece.number} · page {piece.page} · {heading} · {count} tokens"]
        lines += [
            "",
            f"Prefix: `{prefix(piece.source, piece.heading)}`",
            "",
            code_block(piece.text),
        ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
