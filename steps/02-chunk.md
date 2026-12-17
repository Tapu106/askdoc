# Step 2: Cut into pieces

File: `src/askdoc/ingest/chunk.py` · Status: Done ✅

> Moved 2026-12-12: code now lives in `src/askdoc/` and sample PDFs in `samples/`. Paths and commands below are as they were when this step was built; today `chunk.py` is `src/askdoc/ingest/chunk.py`, run as `python -m askdoc.ingest.chunk`.
> The name clash with the built-in `chunk` module is gone: the module is now `askdoc.ingest.chunk`, and the ruff setting was removed.

## 1. Requirements 🔒

Takes the pages from step 1 and cuts them into small pieces of a few sentences each. Each piece
remembers its file, page and section heading. Steps 3-4 embed and save these pieces.

**Method** (decided 2026-12-11): recursive, sentence-based splitting. About 300 tokens per piece,
one sentence of overlap, and a `file › heading` prefix on each piece.

**Example.** `sample_clean.pdf` page 1 becomes two pieces:

| # | Page | Heading | Text (kept clean for quoting) |
|---|---|---|---|
| 1 | 1 | Eligibility | ন্যূনতম সিজিপিএ ৩.৫০ থাকতে হবে। Applicants must be full-time students. |
| 2 | 1 | Payment | বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Payment is made on the 10th of each month. ¶ আবেদন ফি ৫০০ টাকা। The fee is non-refundable. |

What gets embedded for piece 2: `sample_clean.pdf › Payment: বৃত্তির পরিমাণ …`

**Cases to handle**
1. Section fits in the size limit: one piece.
2. Section over the limit: split at paragraphs, then sentences. Each next piece repeats the last sentence of the one before (overlap).
3. One sentence longer than the limit: split between words, never inside a word.
4. Heading line (short line, no sentence-end mark), for example `Payment`: it becomes the heading of the text below it, not a piece of its own. Two headings in a row (`Scholarship Policy`, then `Eligibility`): the last one wins.
5. Page that starts without a heading: it keeps the heading from the earlier page. No heading anywhere yet: the prefix is the file name only.
6. Dot in a decimal number or abbreviation (`৩.৫০`, `3.50`, `Dr.`, `e.g.`): not a sentence end.
7. Sentence mixing Bengali and English: kept whole. Splits happen only at `।` `?` `!` `.`.
8. Bullet list: each item is one unit. Items stay together in one piece when they fit.
9. `EMPTY` page: no pieces. `LEGACY_FONT` page: no pieces (see decision 1). `CHECK` page: cut as normal.
10. Extra spaces inside a line (`বৃত্তি   প্রতি`): collapsed to one space.
11. Sentence running across a page break: cut at the break. Accepted for v1.
12. One fact spread over two pieces: the overlap covers it for v1. Accepted.
13. No page gives any text: an empty list, no error.

**Requirements**
1. Input is the list of pages from `read_pdf`. Output is a list of pieces, in reading order.
2. Each piece has: source file, page number, piece number (1, 2, 3 … across the whole file), heading, and text. It can also give the text to embed: `file › heading: text`, or `file: text` when there is no heading.
3. Never join text from two pages. Never mix two sections in one piece. Never cut inside a word.
4. The text to embed stays within about 300 tokens, prefix included. Tokens are counted with the embedding model's tokenizer (see decision 2).
5. Split recursively: section, then paragraph, then sentence, then word. Go down a level only when a part is still too big. Neighbouring parts are packed together up to the limit.
6. Overlap: when a section needs more than one piece, each next piece starts with the last sentence of the piece before.
7. Sentence end is `।`, `?`, `!` or `.` followed by a space or line end. Not a `.` between digits, and not a `.` in a short list of known abbreviations.
8. Lines inside a paragraph are joined with one space. Runs of spaces become one. Text stays NFC.
9. Same pages always give the same pieces.
10. The function does not print. The command `python chunk.py <file.pdf>` prints every piece: page, piece number, heading, token count and text. It also lists skipped pages and why.
11. Size, overlap and tokenizer name live in `config.py`.

**Decisions for you**
1. Skip `LEGACY_FONT` pages: their text is Latin garbage and would only pollute search. The command shows them as skipped. Recommended.
2. Count tokens with the XLM-RoBERTa tokenizer now. Both model choices for step 3 (BGE-M3 and multilingual-E5) use it, so the model pick can still wait. It adds one small package (`tokenizers`) and a one-time download of a few MB. Recommended over a rough word count, since Bengali uses far more tokens per word than English.
3. Headings are one level only: the nearest heading above, moved out of the text into the prefix. No `Policy › Section › Subsection` chains, since plain text does not show heading sizes.
4. Test files: in phase 2, add one more sample PDF, `sample_long.pdf`. It has a section longer than 300 tokens, a bullet list, decimals and abbreviations, and a page that continues a section without a heading. Today's samples are too small to ever split. Exact edge cases (one giant sentence, for example) use short text written straight into the tests.

**Out of scope**
- Nested heading levels, tables, removing repeated headers and footers.
- Repairing `LEGACY_FONT` or `CHECK` text.
- Small-to-big retrieval, semantic or LLM chunking (later upgrades, only if a test question fails).

Approved by user: ✅ 2026-12-12, all 4 decisions as suggested

## 2. Tests

Test file: `tests/test_chunk.py` (25 tests). New sample: `tests/fixtures/sample_long.pdf`, described in `tests/fixtures/README.md`.

Before code: ran against a throwaway stub (functions raise `NotImplementedError`, then the stub was deleted). 24 failed. 1 passed: `test_r4_both_candidate_models_count_the_same`, which checks the tokenizer library, not our code.

| Test | Checks | Before code | After code |
|------|--------|:---:|:---:|
| `test_c1_section_that_fits_is_one_piece` | C1, R5 (two paragraphs packed) | ❌ | ✅ |
| `test_c2_long_section_splits_with_one_sentence_overlap` | C2, R6 | ❌ | ✅ |
| `test_c3_giant_sentence_is_cut_between_words` | C3, R3 | ❌ | ✅ |
| `test_c4_heading_line_becomes_the_prefix` | C4, R2 | ❌ | ✅ |
| `test_c5_page_without_heading_keeps_the_earlier_heading` | C5 | ❌ | ✅ |
| `test_c5_no_heading_at_all_uses_file_name_only` | C5, R2 | ❌ | ✅ |
| `test_c6_decimal_and_abbreviation_dots_do_not_end_a_sentence` | C6, R7 | ❌ | ✅ |
| `test_c7_mixed_language_sentence_is_kept_whole` | C7, R7 | ❌ | ✅ |
| `test_c8_bullet_items_stay_together_one_per_line` | C8 | ❌ | ✅ |
| `test_c9_empty_and_legacy_pages_give_no_pieces` | C9, decision 1 | ❌ | ✅ |
| `test_c10_extra_spaces_are_collapsed` | C10, R8 | ❌ | ✅ |
| `test_c13_no_text_gives_empty_list` | C13 | ❌ | ✅ |
| `test_r1_r2_fields_order_and_numbering` | R1, R2 | ❌ | ✅ |
| `test_r3_every_sentence_comes_from_its_own_page` | R3 | ❌ | ✅ |
| `test_r3_r6_no_overlap_across_sections` | R3, R6 | ❌ | ✅ |
| `test_r4_pieces_stay_within_the_token_limit` | R4 | ❌ | ✅ |
| `test_r4_count_tokens_uses_the_model_tokenizer` | R4, decision 2 | ❌ | ✅ |
| `test_r4_both_candidate_models_count_the_same` | decision 2 | ✅ (library fact) | ✅ |
| `test_r5_small_parts_are_packed_not_one_piece_per_paragraph` | R5 | ❌ | ✅ |
| `test_r8_text_is_nfc` | R8 | ❌ | ✅ |
| `test_r9_same_pages_give_same_pieces` | R9 | ❌ | ✅ |
| `test_r10_chunk_pages_prints_nothing` | R10 | ❌ | ✅ |
| `test_r10_command_prints_pieces_and_skipped_pages` | R10 | ❌ | ✅ |
| `test_r10_command_error_is_short_and_clear` | R10 | ❌ | ✅ |
| `test_r11_settings_live_in_config` | R11 | ❌ | ✅ |

Cases 11 and 12 are accepted limits, so they have no test.

**Found while writing the tests**
- Bullet markers (`•`) do not come out of the PDF. List items come out as indented lines, so "indented line" is how we spot an item.
- Python 3.11 has an old built-in module also named `chunk`. Our `chunk.py` takes priority on import, but ruff sorted it as built-in. Fixed with one ruff setting in `pyproject.toml`.
- Step 1 issue, out of scope here: PyMuPDF loses some Bengali letters from Chrome-printed PDFs (`শিক্ষার্থী` → `শিক্ষাথী`, `লাইব্রেরি` → `লাইেরি`). Five macOS Bengali fonts each lost about 7 of 103 words, and the page verdict still says `OK`.

## 3. Game plan 🔒

**Approach, in plain words**
1. Skip pages marked `EMPTY` or `LEGACY_FONT`.
2. Read each page line by line and label every line:
   - blank line: ends a paragraph;
   - indented line, or one starting with `•` `-` `*`: a list item, kept on its own line;
   - short line (8 words or fewer) not ending in `।` `.` `?` `!` `:` `;` `,`: a heading;
   - any other line: joined to the current paragraph with one space.
3. A heading sets the current heading. It stays set across pages until the next heading.
4. A section is the run of paragraphs and items under one heading on one page.
5. Turn each section into building blocks, going down only when needed:
   - a paragraph or item that fits the limit is one block;
   - one that doesn't fit is split into sentences;
   - a sentence that still doesn't fit is split into runs of words.
6. Pack blocks into a piece until the next one would go over the limit. Blocks from different paragraphs join with a line break; sentences from one paragraph join with a space.
7. When a piece is full, the next piece starts with the last sentence of the full one (the overlap), if it fits together with the next block.
8. Size check: count the tokens of the full text to embed, `file › heading: text`, so the prefix counts too.
9. Sentence split: cut after `।` `?` `!` `.` when a space or line end follows.
   - A decimal (`3.50`) is safe on its own: no space follows the dot.
   - After the split, glue a part back to the next one if it ends in a known abbreviation: `Dr.` `Mr.` `Mrs.` `Ms.` `Prof.` `e.g.` `i.e.` `vs.` `No.`

**Functions** (`chunk.py`)
- `Piece`: frozen dataclass with `source`, `page`, `number`, `heading`, `text`, and an `embed_text` property.
- `chunk_pages(pages: list[Page], max_tokens: int = config.CHUNK_MAX_TOKENS) -> list[Piece]`: the main function. Pure, prints nothing.
- `split_sentences(text: str) -> list[str]`: splits at line breaks and sentence ends.
- `count_tokens(text: str) -> int`: token count without special tokens.
- `load_tokenizer() -> Tokenizer`: loads `config.TOKENIZER_NAME` once and reuses it (`functools.cache`). This is the one cached object, so the 17 MB file is not reloaded on every count.
- Small helpers: `parse_lines(text)` labels lines; `to_blocks(...)` does the recursive split; `pack(...)` fills pieces with overlap.
- `main(argv: list[str] | None = None) -> int`: the `python chunk.py file.pdf` command.
  - Usage error: exit 2.
  - `ReadError`: prints `error: …`, exit 1.
  - Otherwise prints `skipped page N: VERDICT`, then `--- piece N | page P | heading | T tokens ---` and the text for every piece.

**Settings added to `config.py`** (new file)
- `TOKENIZER_NAME = "BAAI/bge-m3"`
- `CHUNK_MAX_TOKENS = 300`
- `CHUNK_OVERLAP_SENTENCES = 1`

**Packages:** `tokenizers` (already added to `requirements.txt`). It brings `huggingface_hub` for the download.

**Risks and open questions**
- **Heading rule is a guess.** A short wrapped line with no end mark could be mistaken for a heading. It holds on our samples. If a real PDF breaks it, we change the rule.
- **Indented lines are treated as list items.** A PDF that indents normal paragraphs would turn each line into an "item".
- **Overlap and limit can fight.** If the overlap sentence plus the next block don't fit, that piece has no overlap. This is rare at 300 tokens.
- **First run needs internet** to download the tokenizer. Offline with no cache gives a download error. The command shows it as a short error, not a traceback.
- **Hugging Face warning.** It prints "unauthenticated requests" on stderr at download. Harmless.
- **Name clash** with the built-in `chunk` module, as above. Keeping the name `chunk.py`, since Python 3.13 removes the old module.
- **Bad Bengali from step 1** (lost letters) flows through as is. Chunking cannot fix it.

Approved by user: ✅ 2026-12-12

## 4. Implementation notes

- `config.py` (new): `TOKENIZER_NAME`, `CHUNK_MAX_TOKENS`, `CHUNK_OVERLAP_SENTENCES`.
- `chunk.py` follows the plan: `parse_lines` labels lines, `to_blocks` does the recursive split, `pack` fills pieces with overlap. `count_tokens` uses a tokenizer loaded once.
- `requirements.txt`: added `tokenizers>=0.19`.
- `pyproject.toml`: ruff `known-first-party = ["chunk", "config", "read"]`, for the name clash with the built-in `chunk` module.
- One small addition to the plan: a word longer than the whole limit stays whole, even if that one piece goes over. Cutting it would break the rule "never cut inside a word".
- Packing is greedy: fill a piece to the limit, then start the next. A long section can therefore end in one full piece and one small piece. `sample_long.pdf` page 1 gives 300 + 52 tokens. That is fine for search. Evening out piece sizes would be a later tweak, only if a test question fails.

## 5. Result

- `pytest`: 43 passed (25 new, 18 from step 1)
- `ruff check`: clean, `ruff format --check`: clean
- Checked by eye with `python chunk.py`:
  - `sample_long.pdf` gives 4 pieces:
    - piece 1: Hostel Rules, page 1, 300 tokens. The fee list stays together, one item per line. `Dr.`, `e.g.`, `৩.৫০` and `3.50` are not split.
    - piece 2: Hostel Rules, page 1, 52 tokens. It starts with the overlap sentence `কোনো অতিথি রাতে থাকতে পারবে না।`.
    - piece 3: page 2, still Hostel Rules (no heading on that page).
    - piece 4: Library.
  - `sample_clean.pdf` gives 3 pieces: Eligibility, Payment (2 paragraphs), Renewal. Page 2 is listed as skipped (`EMPTY`).
  - `sample_problems.pdf`: page 1 is skipped (`LEGACY_FONT`). Page 2 (`CHECK`) and page 3 give one piece each.
  - Usage error: exit 2. Locked PDF: `error: … password protected`, exit 1.
- Not yet done: run on your own real PDF. The heading and list-item rules are tested only on our samples.
