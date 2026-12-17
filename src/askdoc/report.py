"""Markdown helpers for the readable report files the commands write to output/."""

import re
from pathlib import Path

from askdoc import config


def code_block(text: str) -> str:
    """Show text exactly as written: Markdown symbols stay plain, line breaks stay."""
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}text\n{text}\n{fence}"


def table_cell(text: str) -> str:
    return text.replace("|", "\\|")


def write_report(source: str, kind: str, markdown: str) -> Path:
    """Write output/<file name without .pdf>.<kind>.md, replacing any old one."""
    path = Path(config.OUTPUT_DIR) / f"{Path(source).stem}.{kind}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
    return path
