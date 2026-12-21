# Step 8: Show answer and sources

File: `src/askdoc/main.py` (formatting in `src/askdoc/answer/show.py`) · Status: Done ✅

## 1. Requirements 🔒

Turn step 7's raw result into what the user reads: the answer, then a "Sources:" list that turns each cited piece number into file name, page and a short quote in the original language. Plus the main command you use day to day: ask a question, get the answer, ask the next one.

**How it works, in plain words.** Step 7 gives back `found`, the answer text with `[n]` markers, and `cited`. `[n]` means "the n-th piece search kept". Step 8 looks each `[n]` up in that list and prints where it came from, so you can open the PDF and check.

```
$ python -m askdoc.main "How much is the hostel seat rent?"
The hostel seat rent is 3,500 taka for a single room or 2,000 taka for a shared room [1].

Sources:
[1] sample_long.pdf, page 1 (Hostel Rules): "Hostel fees are paid every month: সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা Shared room…"

$ python -m askdoc.main "Is there a swimming pool?"
Not found in the document
```

Without a question it keeps asking, so the 4 GB embedding model loads once, not per question:

```
$ python -m askdoc.main
askdoc: ask about your saved PDFs (exit to stop)
> বৃত্তি কত টাকা মাসে?
৫,০০০ টাকা [1]

Sources:
[1] sample_clean.pdf, page 1 (Payment): "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Payment is made on the 10th of each month."
> exit
```

**Cases to handle**
1. Answer found with valid citations: answer, blank line, "Sources:", one line per source.
2. Not found (step 7 says `found` false, or search kept nothing): print exactly `Not found in the document`, no sources.
3. A `[n]` in the answer text that isn't one of the pieces given (e.g. `[7]` when 3 were given): remove it from the text and add a note line, `(removed citation [7]: no such piece)`. Step 7 already rejects bad numbers in `cited`; this catches the text.
4. Found, but no citation at all (no valid `[n]` in the text and `cited` empty): unsupported, so print `Not found in the document`.
5. Two cited pieces on the same page of the same file: that page is listed once, with both numbers: `[1][3] sample.pdf, page 2 …`.
6. A number in `cited` but not in the text, or in the text but not in `cited`: both count as sources (the answer used them either way).
7. Long piece: the quote is cut to about 120 characters at a word boundary, ending with `…`. Bengali and English kept as written.
8. Interactive mode: empty question → ask again (no error); `exit`, `quit` or Ctrl-D → stop; Ctrl-C → stop without a traceback.
9. Per-question errors (question too long, Ollama timeout, bad reply): one line `error: …`, then the next question. Setup errors at start (Ollama down, model missing, no files saved, model mismatch): one line, exit 1.

**Requirements**
1. Output format: the answer, a blank line, `Sources:`, then one line per source: `[n] <file>, page <p> (<heading>): "<quote>"`. Heading left out when the piece has none.
2. Sources appear in the order of their first `[n]` in the answer, then any extra from `cited`.
3. Only pieces that search kept for this question can appear as sources.
4. The not-found reply is always exactly `Not found in the document`, in every case that isn't a supported answer.
5. Formatting is a pure function (answer and pieces in, text out), tested without Ollama or the embedding model.
6. One command, `python -m askdoc.main`: with a question it answers once; without, it asks in a loop. Ollama is checked once at start.
7. Exit codes: 0 after answering (found or not), 1 on a setup error, 2 on wrong usage.

**Decisions for you**
1. **Command name: `python -m askdoc.main`** (recommended): matches the project plan (`main.py`) and the other `python -m askdoc.<stage>.<file>` commands. The other option is `python -m askdoc` (one more tiny file, `__main__.py`).
2. **Same page, two pieces: one line with both numbers** (recommended), quote from the first. The plan says list each page once. Other option: one line per piece, the page shown twice.
3. **Quote: first ~120 characters of the piece text** (recommended), without the `file › heading` prefix. Simple and always from the real text. Picking the exact sentence that supports the claim is a later upgrade if step 9 shows quotes that don't help.
4. **Keep step 7's raw command** `python -m askdoc.answer.ask` for debugging (recommended): it shows `found` and `cited` as they came from the LLM, useful when an answer looks wrong. No extra work.

**Out of scope**
- Colors, a web page, chat history or follow-up questions ("and the renewal?").
- Adding or removing files from this command: `python -m askdoc.store.db add|remove` does that.
- Choosing a better quote sentence, opening the PDF at the page.
- Translating quotes: they stay in the PDF's language.
- The 11 acceptance questions (step 9).

Approved by user: ✅ 2026-12-20, all 4 decisions as suggested (`python -m askdoc.main`, same page on one line, first ~120 characters as quote, keep step 7's raw command)

## 2. Tests

Test files: `tests/test_show.py` (formatting, pure function) and `tests/test_main.py` (the command, with Ollama, search and the LLM replaced by fakes, so no model loads).

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_c1_r1_answer_then_sources` | C1, R1 | ❌ | ✅ |
| `test_r1_heading_left_out_when_missing` | R1 | ❌ | ✅ |
| `test_c2_r4_not_found_is_exact` | C2, R4 | ❌ | ✅ |
| `test_c3_r3_citation_to_a_piece_not_given_is_removed_and_noted` | C3, R3 | ❌ | ✅ |
| `test_c4_found_without_any_citation_is_not_found` | C4, R4 | ❌ | ✅ |
| `test_c5_same_page_listed_once_with_both_numbers` | C5 | ❌ | ✅ |
| `test_c6_r2_sources_in_answer_order_then_extra_cited` | C6, R2 | ❌ | ✅ |
| `test_c6_cited_but_not_marked_in_text_still_counts` | C6 | ❌ | ✅ |
| `test_repeated_marker_gives_one_source` | R1 | ❌ | ✅ |
| `test_c7_short_quote_kept_whole_and_whitespace_joined` | C7 | ❌ | ✅ |
| `test_c7_long_quote_cut_at_a_word_with_ellipsis` (English and Bengali) | C7 | ❌ | ✅ |
| `test_r6_one_question_prints_answer_and_sources` | R6 | ❌ | ✅ |
| `test_c2_r7_not_found_still_exits_0` | C2, R7 | ❌ | ✅ |
| `test_r7_wrong_usage` | R7 | ❌ | ✅ |
| `test_c9_ollama_down_at_start` | C9 | ❌ | ✅ |
| `test_c9_no_files_saved_is_a_setup_error` | C9 | ❌ | ✅ |
| `test_c9_question_error_in_one_shot_exits_1` | C9, R7 | ❌ | ✅ |
| `test_c8_r6_loop_asks_until_exit` (blank line skipped, Ollama checked once) | C8, R6 | ❌ | ✅ |
| `test_c8_loop_stops_cleanly` (`quit`, ` EXIT `, Ctrl-D, Ctrl-C) | C8 | ❌ | ✅ |
| `test_c9_loop_continues_after_a_question_error` | C9 | ❌ | ✅ |
| `test_c9_loop_stops_on_setup_error` | C9 | ❌ | ✅ |

Red run (2026-12-20), against throwaway stubs deleted right after: 24 of 24 fail (21 tests, one with 4 inputs). Without the stubs both files fail at import, since `show.py` and `main.py` don't exist yet.

## 3. Game plan 🔒

**Approach:** two small files. `answer/show.py` is pure text work: it reads the `[n]` markers in step 7's answer, drops the ones that point at no piece, and builds the source lines. `main.py` is the command: check Ollama once, open the database, then answer one question or loop, using step 6 `search`, step 7 `answer` and `format_answer`.

```
Answer(found, text, cited) + kept pieces
  → not found?                                → "Not found in the document"
  → find [n] in text: n not 1..pieces?        → remove it, note it
  → sources = [n] in text order, then extra cited, no repeats
  → none left?                                → "Not found in the document"
  → group by (file, page), first-seen order   → "[1][2] file, page p (heading): "quote""
  → text + blank line + "Sources:" + lines + notes
```

**Files**
- `src/askdoc/answer/show.py`: `format_answer`, `quote`.
- `src/askdoc/main.py`: `main`, `ask`.
- `README.md`: the main command at the top of "Try the steps".

**Functions**
- `format_answer(answer: Answer, results: list[Result]) -> str`: the flow above. Markers found with the pattern `\s*\[(\d+)\]`; a bad one is removed together with the space before it, so `3.50 [7].` becomes `3.50.`. Notes go after the source lines: `(removed citation [7]: no such piece)`. Uses `NOT_FOUND` from `store/search.py`, so the wording lives in one place.
- `quote(text: str, limit: int = config.QUOTE_CHARS) -> str`: joins whitespace (line breaks become spaces). Up to `limit` characters: returned whole. Longer: cut at the last space before `limit`, then `…`.
- `ask(conn, question: str) -> str`: `format_answer(answer(question, search(conn, question)), results)`. Raises what search and answer raise.
- `main(argv: list[str] | None = None) -> int`:
  - more than one argument → `usage: python -m askdoc.main ["<question>"]`, exit 2.
  - `check_ollama()`; `AskError` → `error: …`, exit 1 (before any search, so the embedding model never loads).
  - `connect(Path(config.DB_PATH))`, closed at the end.
  - one question: print `ask(...)`, exit 0; `SearchError`, `AskError`, `ValueError` → `error: …`, exit 1.
  - no question: print `askdoc: ask about your saved PDFs (exit to stop)`, then `input("> ")` in a loop. Blank → ask again; `exit`/`quit` (any case, spaces ignored) or Ctrl-D → exit 0; Ctrl-C at the prompt or while answering → exit 0 without a traceback. `AskError`, `ValueError` → `error: …` and the next question. `SearchError` (no files saved, model mismatch) → `error: …`, exit 1.
- The embedding model loads once per run already: `load_model()` is cached (step 3), so the loop reuses it.

**Settings added to `config.py`**
- `QUOTE_CHARS = 120`

**Risks and open questions**
- In the loop, "no files saved" shows on the first question, not before the prompt: search checks the database only when asked. Checking at start would load every vector an extra time; the user sees the same one-line error either way.
- Ctrl-C exits 0, not the usual 130. Simpler, and nothing reads the exit code of an interactive session.
- The first ~120 characters may not hold the fact the answer uses (a long piece with the fact at the end). Step 9 will show it; the fix is picking the best sentence.
- A 4B model may write `[n]` in odd places (e.g. `[1, 2]`). Only `[1]`-style markers count; `cited` still lists the sources, so nothing is lost.

Approved by user: ✅ 2026-12-20

## 4. Implementation notes

- Built as planned: `answer/show.py` (`format_answer`, `quote`), `main.py` (`main`, `ask`, `loop`), `QUOTE_CHARS = 120` in `config.py`.
- `loop` is its own function so `main` stays short; Ctrl-C anywhere in the loop (prompt or while answering) exits 0.
- No changes to steps 6 and 7.

## 5. Result

- `pytest`: 176 passed with `ASKDOC_LIVE=1` (24 new); 172 passed, 4 skipped without it
- `ruff check`: clean, `ruff format`: clean
- Real run on the saved database (local qwen3.5:4b):

```
$ python -m askdoc.main "How much is the hostel seat rent?"
The hostel seat rent is 3,500 taka for a single room or 2,000 taka for a shared room [1].

Sources:
[1] sample_long.pdf, page 1 (Hostel Rules): "হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা। Students must return to the hostel by 10 pm every night. দেরিতে ফিরলে হল…"

$ python -m askdoc.main
askdoc: ask about your saved PDFs (exit to stop)
> বৃত্তি কত টাকা মাসে?
৫,০০০ টাকা [1]

Sources:
[1] sample_clean.pdf, page 1 (Payment): "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Payment is made on the 10th of each month. আবেদন ফি ৫০০ টাকা। The fee is…"
> What CGPA do I need to keep the scholarship?
To renew the scholarship, a CGPA of 3.50 is required [2].

Sources:
[2] sample_clean.pdf, page 3 (Renewal): "বৃত্তি প্রতি বছর নবায়ন করতে হবে। Renewal requires a CGPA of 3.50.† † Copyright © 2026 Example University. All rights…"
> Is there a swimming pool?
Not found in the document
> exit
```

**Seen by eye, for step 9:**
- The hostel quote is the start of a long piece (the curfew rule), not the fee line the answer used: the known risk of "first 120 characters". The page and heading are right, so the user can still check it. Fix if step 9 needs it: quote the sentence that holds the answer's numbers or words.
- The renewal quote shows the PDF footer ("† † Copyright © 2026…"): step 1's accepted v1 limit (repeated header/footer text).
