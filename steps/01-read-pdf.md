# Step 1: Read PDF

File: `src/askdoc/ingest/read.py` · Status: Done ✅

> Moved 2026-12-12: code now lives in `src/askdoc/` and sample PDFs in `samples/`. Paths and commands below are as they were when this step was built; today `read.py` is `src/askdoc/ingest/read.py`, run as `python -m askdoc.ingest.read`.

## 1. Requirements 🔒

Turns one PDF into plain text, one entry per page, keeping the page number. Flags pages whose text did not come out cleanly, so bad input is caught here and not at answer time.

**Input and output**
- In: path to one PDF file.
- Out: a list of pages. Each page has `source` (file name), `number` (1-based, as a reader sees it), `text`, and `verdict`.

**Cases to handle**

| # | Case | What happens |
|---|------|--------------|
| C1 | Text PDF with proper Unicode Bengali and English | Text extracted, verdict `OK` |
| C2 | Bengali in an old font encoding (Bijoy, SutonnyMJ): comes out as Latin junk like `evsjv` | Verdict `LEGACY_FONT`, with a message saying the PDF must be re-exported with a Unicode font |
| C3 | Scanned page: no text layer | Empty text kept, verdict `EMPTY` (needs OCR, out of scope) |
| C4 | Bengali letters in the wrong order (vowel sign or hasanta at the start of a word, for example `িক` instead of `কি`) | Verdict `CHECK`, with how many such words were found |
| C5 | File missing, not a PDF, or corrupt | Clear error naming the file. No crash trace |
| C6 | Password-protected PDF | Clear error: "password protected, not supported" |
| C7 | PDF with zero pages | Clear error |
| C8 | Two-column layout or table | Reading order may scramble. Accepted for v1, checked by eye |
| C9 | Header, footer or page number repeated on every page | Kept as is. Accepted for v1 |
| C10 | English word broken with a hyphen at line end (`compre-` / `hensive`) | Kept as is. Accepted for v1 |

**Requirements**

| # | Requirement |
|---|-------------|
| R1 | Every page of the PDF is returned, in order, including empty ones |
| R2 | Page numbers start at 1 and match the page a reader sees |
| R3 | Text is Unicode NFC-normalized, so the same Bengali word always has the same bytes |
| R4 | Line breaks are kept (step 2 needs them to find headings). Extra spaces at line ends are removed |
| R5 | Each page gets exactly one verdict: `OK`, `EMPTY`, `LEGACY_FONT` or `CHECK`. Checked in that order of severity: `EMPTY` first, then `LEGACY_FONT`, then `CHECK` |
| R6 | Same PDF in, same output out, every time |
| R7 | Errors (C5, C6, C7) raise one error type with a clear message; nothing is printed from inside the read function |
| R8 | A command `python read.py <file.pdf>` prints each page's number, verdict, letter counts and the first 400 characters, for checking by eye |

**Out of scope**
- OCR for scanned pages
- Fixing legacy-font text (only detecting it)
- Rebuilding columns or tables
- Removing headers, footers or hyphens
- Reading a whole folder (main.py will loop over files later)

**Decisions (answered by user)**
1. One file per call. The folder loop goes in `main.py` later.
2. Legacy font is flagged per page as `LEGACY_FONT`, not a hard stop. The caller decides. (Changes the plan doc's "stop".)
3. One or more wrongly ordered words make a page `CHECK`.
4. ~~Test PDFs are generated in code by the tests.~~ Changed by user 2026-12-12: sample PDF files live in `tests/fixtures/` and are committed. All made up; no real document is committed.

Approved by user: ✅ 2026-12-12

## 2. Tests

Test file: `tests/test_read.py`. It reads the sample PDFs in `tests/fixtures/`; [tests/fixtures/README.md](../tests/fixtures/README.md) lists what each page holds and which verdict it expects.

**Sample PDFs**

| File | Pages | What it tests |
|------|:---:|---|
| `sample_clean.pdf` | 3 | A well-made PDF (printed by Chrome with a Unicode Bengali font): page 1 Bengali + English, page 2 blank, page 3 Bengali + English with a `†` and `©` |
| `sample_problems.pdf` | 3 | One planted problem per page: page 1 Bijoy text, page 2 three wrongly ordered words, page 3 decomposed ো |
| `sample_locked.pdf` | 3 | `sample_clean.pdf` with a password |
| `sample_no_pages.pdf` | 0 | A valid PDF with no pages |

Missing file, corrupt bytes and a `.txt` file (C5) are made inside the tests, since they are not real PDFs.

**Interface the tests expect** (the game plan can change internals, not this)
- `read_pdf(path: Path) -> list[Page]`
- `Page` fields: `source`, `number`, `text`, `verdict` (`"OK"`, `"EMPTY"`, `"LEGACY_FONT"`, `"CHECK"`), `note`
- `ReadError` for every failure that stops a file

| Test | Uses | Checks | Before code | After code |
|------|------|--------|:---:|:---:|
| `test_c1_clean_bengali_and_english_page_is_ok` | clean p1 | C1 | ❌ | ✅ |
| `test_c1_footnote_marks_do_not_look_like_legacy_font` | clean p3 | C1 | ❌ | ✅ |
| `test_c2_bijoy_page_is_legacy_font` | problems p1 | C2 | ❌ | ✅ |
| `test_c3_blank_page_is_empty` | clean p2 | C3 | ❌ | ✅ |
| `test_c4_wrong_letter_order_is_check` (note names `িক`, `্কর`, `োন`) | problems p2 | C4 | ❌ | ✅ |
| `test_c5_missing_file_raises` | made in test | C5 | ❌ | ✅ |
| `test_c5_corrupt_pdf_raises` | made in test | C5 | ❌ | ✅ |
| `test_c5_non_pdf_file_raises` (PyMuPDF opens `.txt` silently) | made in test | C5 | ❌ | ✅ |
| `test_c6_password_pdf_raises` | locked | C6 | ❌ | ✅ |
| `test_c7_zero_page_pdf_raises` | no_pages | C7 | ❌ | ✅ |
| `test_r1_r2_r5_all_pages_in_order_with_one_verdict_each` | clean, problems | R1, R2, R5 | ❌ | ✅ |
| `test_r2_source_is_file_name_only` | clean | R2 | ❌ | ✅ |
| `test_r3_text_is_nfc_normalized` (PyMuPDF does not normalize) | problems p3 | R3 | ❌ | ✅ |
| `test_r4_line_breaks_kept_and_line_ends_trimmed` | clean p1 | R4 | ❌ | ✅ |
| `test_r6_same_input_same_output` | problems | R6 | ❌ | ✅ |
| `test_r7_read_prints_nothing` | clean | R7 | ❌ | ✅ |
| `test_r8_command_prints_each_page` | clean | R8 | ❌ | ✅ |
| `test_r8_command_reports_error_without_traceback` | made in test | R7, R8 | ❌ | ✅ |

Red check (2026-12-12): without `read.py`, pytest stops at import. Against an empty stub, all 18 are red. Cases C8-C10 are accepted as is and have no test.

**Found while making the samples**
- A decomposed ো printed through Chrome came back as `সোানা` (an extra া). Some real PDFs will have this kind of damage, and the `CHECK` rule will not catch it.
- A sign at the very start of a line (`্কর`) gets attached by PyMuPDF to the end of the line before. The planted words therefore sit mid-line.

## 3. Game plan 🔒

**Approach, in plain words**

1. **Open safely.** Check, in this order, and stop with a `ReadError` that names the file:
   file exists → opens as a PDF (not a `.txt` that PyMuPDF happens to accept) → no password → at least one page.
2. **Get each page's text** with PyMuPDF `get_text("text", sort=True)`. `sort=True` reads blocks top-to-bottom, left-to-right, which fixes most out-of-order blocks in simple layouts.
3. **Clean the text:** NFC-normalize, remove spaces at the end of each line, drop blank lines at the end of the page. Line breaks inside the page stay.
4. **Give each page one verdict**, checking in this order and stopping at the first match:

   | Order | Verdict | Rule |
   |:---:|---|---|
   | 1 | `EMPTY` | No visible characters after cleaning |
   | 2 | `LEGACY_FONT` | At least 3 Bijoy marker characters (`†` `‡` `ˆ` `‰` `Š` `Œ` `¨` `¯`), making up at least 1% of the page's letters. Bijoy writes the very common vowel sign ে as `†` or `‡`, so real Bijoy text is full of them, while English uses `†` at most once or twice as a footnote mark |
   | 3 | `CHECK` | One or more words start with a Bengali sign that can never start a word: a vowel sign (া ি ী ু ূ ৃ ে ৈ ো ৌ), hasanta (্), nukta, or ঁ ং ঃ. Found by Unicode category "mark", so no hand-typed list |
   | 4 | `OK` | None of the above |

5. **Note per page:** empty for `OK`; for the others, one line saying what was found and what to do, for example `2 words start with a vowel sign or hasanta: িক, ্কর` or `looks like Bijoy/SutonnyMJ text; re-export the PDF with a Unicode Bengali font`.
6. **Command:** `python read.py <file.pdf>` prints, per page: `--- sample.pdf | page 1 | OK ---`, the Bengali and Latin letter counts, the note, and the first 400 characters. On `ReadError` it prints `error: ...` to stderr and exits with code 1. No traceback.

**Functions in `read.py`** (about 100 lines)
- `read_pdf(path: Path) -> list[Page]`: the only function other steps use.
- `open_pdf(path: Path) -> pymupdf.Document`: step 1 checks, raises `ReadError`.
- `clean_text(raw: str) -> str`: step 3.
- `judge(text: str) -> tuple[Verdict, str]`: step 4 and 5, returns verdict and note.
- `count_legacy_markers(text: str) -> int` and `find_misordered_words(text: str) -> list[str]`: the two checks, kept separate so each is easy to test and tune.
- `count_scripts(text: str) -> tuple[int, int]`: Bengali and Latin letter counts, for the command output.
- `main(argv: list[str] | None = None) -> int`: the command.
- `Page`: frozen dataclass with `source`, `number`, `text`, `verdict`, `note`. `Verdict` is `Literal["OK", "EMPTY", "LEGACY_FONT", "CHECK"]`. `ReadError(Exception)`.

**Settings**
- The thresholds (3 markers, 1%) and the 400-character preview stay as named constants at the top of `read.py`, since only this file uses them. `config.py` is created in step 2, when the first shared setting (piece size) appears.

**Risks and open questions**
- **Legacy check is a heuristic.** A very short Bijoy snippet (one or two words) can slip through, and a page full of `†` footnote marks could be flagged. Tuned once your real PDF is tried.
- **Not every broken extraction is caught.** In an experiment with a shaped font, PyMuPDF returned `|সানার` for সোনার (the ে was lost) and `áম` for ক্ষমা. No word starts with a sign there, so `CHECK` misses it. The eye check with `python read.py` stays the backstop for every new PDF.
- **`sort=True` on two-column pages** can interleave the columns. Accepted for v1 (C8).

Approved by user: ✅ 2026-12-12

## 4. Implementation notes

Built as planned: `read.py`, about 140 lines with docstrings. Small differences from the plan:
- `clean_text` also drops blank lines at the **start** of a page, not only the end. Harmless, keeps verdicts simple.
- The `CHECK` note reads `words starting with a sign or hasanta: 3 (িক, ্কর, োন)`, showing up to 5 examples.
- Opening errors catch any PyMuPDF exception, since it raises several types for bad files. The original error is kept as the cause.
- `python read.py` with no file or extra arguments prints usage and exits with code 2.

## 5. Result

- `pytest`: 18 passed (2026-12-12)
- `ruff check` and `ruff format --check`: clean
- Checked by eye with `python read.py`:
  - `sample_clean.pdf`: page 1 `OK`, page 2 `EMPTY`, page 3 `OK`. Bengali and English read correctly. Chrome keeps blank lines between paragraphs, which helps step 2 find paragraphs.
  - `sample_problems.pdf`: page 1 `LEGACY_FONT` (6 markers), page 2 `CHECK` (3 words), page 3 `OK` with ো composed.
  - `sample_locked.pdf`: `error: sample_locked.pdf: password protected, not supported`, exit code 1, no traceback.
- Not yet done: run on your own real PDF. Its result would tune the legacy-font thresholds.
