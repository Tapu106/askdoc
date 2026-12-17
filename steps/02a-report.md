# Step 2a: Readable report file

Files: `src/askdoc/ingest/read.py`, `src/askdoc/ingest/chunk.py` (their commands only) · Status: Done ✅

## 1. Requirements 🔒

The step 1 and step 2 commands write their full output to a Markdown file that is easy to read. The console shows only a short summary and the file path.

**Example.** `python -m askdoc.ingest.chunk samples/sample_long.pdf`

Console:
```
sample_long.pdf: 2 pages, 4 pieces, 0 skipped
report: output/sample_long.chunks.md
```

`output/sample_long.chunks.md` (opens formatted in VS Code preview, GitHub or the Claude app):
```
# sample_long.pdf: pieces

| Piece | Page | Heading      | Tokens |
|------:|-----:|--------------|-------:|
| 1     | 1    | Hostel Rules | 300    |
| 2     | 1    | Hostel Rules | 52     |
...

## Piece 1 · page 1 · Hostel Rules · 300 tokens
হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা। Students must return ...
(text with its line breaks kept)
```

**Cases to handle**
1. Normal PDF: the report is written, and the console shows the summary and the path.
2. Skipped pages (`EMPTY`, `LEGACY_FONT`): listed in the report with verdict and note, and counted in the console summary.
3. Page or piece text with Markdown symbols (`*`, `#`, `|`, `_`): shown as written, not turned into formatting.
4. Same PDF run again: the report is replaced, not appended.
5. File that cannot be read (`ReadError`): no report, same short error as today, exit 1.
6. `output/` folder missing: created.

**Requirements**
1. `read` writes `output/<name>.pages.md`. Each page gets its number, verdict, note, letter counts and the **full** text (no 400-character cut).
2. `chunk` writes `output/<name>.chunks.md`. It has a summary table of all pieces, the skipped pages, then each piece with page, heading, token count, the text to embed (`file › heading:` prefix), and the clean text.
3. Line breaks inside page and piece text are kept in the report.
4. The console prints only the summary line and the report path.
5. `output/` is gitignored, like `data/`.
6. Same PDF gives the same report, byte for byte (no timestamps).
7. `read_pdf` and `chunk_pages` do not change. Only the commands change.

**Decisions for you**
1. Format: **Markdown** (recommended). It's plain text, readable even unformatted, and renders in VS Code, GitHub and this app. HTML would look nicer in a browser but is noisy as a file.
2. Report is written **every run**, with the console reduced to a summary (recommended). The other option is to keep today's console output and write the file only with a `--save` flag.
3. Folder: `output/` at the project root, gitignored (recommended).

**Out of scope**
- HTML or PDF reports, and opening the file automatically.
- Reports for later steps (search results, answers). Each later step can add one the same way.

Approved by user: ✅ 2026-12-12, all 3 decisions as suggested

## 2. Tests

New file: `tests/test_report.py` (10 tests). Two old command tests now check the report file instead of the console:
- `test_read.py::test_r8_command_reports_each_page`
- `test_chunk.py::test_r10_command_reports_pieces_and_skipped_pages`

Before code: ran against throwaway stubs (`pages_report` and `pieces_report` raise `NotImplementedError`), then removed them. 11 failed. `test_c5` passed already, since the error behaviour does not change.

| Test | Checks | Before code | After code |
|------|--------|:---:|:---:|
| `test_c1_c6_chunk_command_writes_report_and_short_summary` | C1, C6, R4 | ❌ | ✅ |
| `test_c1_read_command_writes_report_and_short_summary` | C1, R4 | ❌ | ✅ |
| `test_c2_skipped_pages_are_counted_and_listed` | C2 | ❌ | ✅ |
| `test_c3_markdown_symbols_are_shown_as_written` | C3 | ❌ | ✅ |
| `test_c4_rerun_replaces_the_report` | C4, R6 | ❌ | ✅ |
| `test_c5_unreadable_file_writes_no_report` | C5 | ✅ (unchanged behaviour) | ✅ |
| `test_r1_pages_report_has_full_text_and_details` | R1 | ❌ | ✅ |
| `test_r2_r3_chunks_report_has_table_and_every_piece` | R2, R3 | ❌ | ✅ |
| `test_r5_output_folder_is_gitignored` | R5 | ❌ | ✅ |
| `test_r6_same_pages_give_the_same_report` | R6 | ❌ | ✅ |
| `test_read.py::test_r8_command_reports_each_page` | step 1 R8, now via report | ❌ | ✅ |
| `test_chunk.py::test_r10_command_reports_pieces_and_skipped_pages` | step 2 R10, now via report | ❌ | ✅ |

R7 (core functions unchanged) is covered by the 43 existing tests still passing.

## 3. Game plan 🔒

**Approach, in plain words**
1. Building the report and saving it are separate jobs:
   - `pages_report` and `pieces_report` turn data into Markdown text. Pure: no file, no printing.
   - `main` saves the text and prints the 2-line summary.
2. Page and piece text goes inside a code block (```` ```text ````). Inside one, Markdown shows every character as written, keeps line breaks, and treats `*`, `#`, `_` as plain text. That covers C3 and R3 with no escaping.
   - If the text itself holds ```` ``` ````, the fence gets one more backtick than the longest run in the text.
3. Table cells escape `|` as `\|`. That is the only symbol that can break a table.
4. Reports go to `output/<file name without .pdf>.pages.md` or `.chunks.md`, under the current folder. The folder is created if missing. The file is overwritten each run.
5. No dates or times in the report, so the same PDF gives the same file.

**Report layout**
- `output/x.pages.md`:
  - title `# x.pdf: pages`;
  - a table: page, verdict, Bengali letters, Latin letters;
  - then for each page: `## Page 1 · OK`, the letter counts, the note if any, and the full text in a code block (`(no text)` when empty).
- `output/x.chunks.md`:
  - title `# x.pdf: pieces`;
  - a summary line;
  - a table: piece, page, heading, tokens;
  - skipped pages, as a table of page, verdict and note, or `Skipped pages: none`;
  - then for each piece: `## Piece 1 · page 1 · Hostel Rules · 300 tokens`, the line ``Prefix: `x.pdf › Hostel Rules: ` ``, and the text in a code block.
  - Showing the prefix once, instead of the whole embed text a second time, keeps the report short.

**Functions**
- New file `src/askdoc/report.py` (Markdown helpers shared by the steps):
  - `code_block(text: str) -> str`
  - `table_cell(text: str) -> str`
  - `write_report(source: str, kind: str, markdown: str) -> Path`: writes `output/<stem>.<kind>.md` and returns the path.
- `read.py`:
  - `pages_report(pages: list[Page]) -> str`
  - `summary(pages: list[Page]) -> str`: `x.pdf: 3 pages, 2 OK, 1 EMPTY`. Verdicts are counted in the order OK, CHECK, LEGACY_FONT, EMPTY, leaving out zeros.
  - `main` writes the report and prints the summary and the path. `PREVIEW_CHARS` is removed.
- `chunk.py`:
  - `pieces_report(pages: list[Page], pieces: list[Piece]) -> str`
  - `main` prints `x.pdf: 2 pages, 4 pieces, 0 skipped` and the path.

**Settings added to `config.py`**
- `OUTPUT_DIR = "output"`, relative to the folder you run the command from.

**Other changes:** add `output/` to `.gitignore`. Update the run examples in `README.md`.

**Risks and open questions**
- **The folder depends on where you run the command.** Run it from the project root to get `askdoc/output/`. Tests rely on this to write into a temporary folder.
- **Code blocks show text in a monospace font.** Bengali still renders, using the editor's fallback font, and it may look a little wider.
- **A `` ` `` in a heading** would break the inline code in the `Prefix:` line. Rare; accepted.

Approved by user: ✅ 2026-12-12

## 4. Implementation notes

- New `src/askdoc/report.py`: `code_block`, `table_cell`, `write_report`.
- `read.py`: `pages_report` and `summary` added. `main` now writes the report and prints 2 lines. `PREVIEW_CHARS` removed.
- `chunk.py`: `pieces_report` and `summary` added. `main` now writes the report and prints 2 lines.
- `config.py`: `OUTPUT_DIR = "output"`. `.gitignore`: `output/`.
- Test fix during implementation: the two rewritten old tests looked for lowercase `page 1`. The approved layout writes `## Page 1` and lists skipped pages in a table, so the tests now check `Page 1` and `| 1 | LEGACY_FONT |`. Code unchanged.

## 5. Result

- `pytest`: 53 passed (10 new)
- `ruff check`: clean, `ruff format --check`: clean
- Checked by eye:
  - `chunk` on `sample_long.pdf` and `sample_problems.pdf`, and `read` on `sample_long.pdf`.
  - Console shows 2 lines each.
  - Reports in `output/` show a summary table, the skipped-pages table with the note, and each piece with prefix and text, line breaks kept.
  - `git check-ignore` confirms `output/` is ignored.
