# Step 8b: Quote the sentence that supports the answer

File: `src/askdoc/answer/show.py` · Status: Done ✅

## 1. Requirements 🔒

Today each source line quotes the first ~120 characters of its piece. When the fact sits later in the piece, the quote shows something unrelated. Example from a real run:

```
> what is the rent
The rent for a single room is 3,500 taka per month, and for a shared room it is 2,000 taka per month [2].

Sources:
[2] sample_long.pdf, page 1 (Hostel Rules): "হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা। Students must return to the hostel by 10 pm every night. দেরিতে ফিরলে হল…"
```

The quote is the curfew rule. The answer came from two lines further down. Step 8b quotes those instead:

```
[2] sample_long.pdf, page 1 (Hostel Rules): "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা … Shared room: 2,000 taka per month"
```

**How it works, in plain words.**

1. Cut the cited piece into sentences, with the same splitter step 2 uses (it breaks at `।` `.` `?` `!` and at line ends, and keeps `3.50` and `Dr.` whole).
2. Give each sentence a score: how many words and numbers it shares with the answer. Numbers count more than words, since they are the facts users check. Bengali digits count as the same numbers: `৩,৫০০` matches `3,500`.
3. Quote the best sentence. If a second sentence also shares a number, add it (in reading order, joined by ` … `).
4. If no sentence shares anything, quote the start of the piece, as today.

For the rent example: "Shared room: 2,000 taka per month" shares `2,000`, `shared`, `room`, `taka`, `month`; "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা" shares `3,500`. The curfew sentences share nothing.

**Cases to handle**
1. Fact in the middle or end of the piece: that sentence is quoted, not the start.
2. English answer, Bengali sentence with the number: matched through the digits (`৩,৫০০` = `3,500`).
3. Nothing in common (e.g. a Bengali answer for an English sentence with no numbers): start of the piece, as today.
4. Two sentences share numbers with the answer: both, in reading order, `a … b`.
5. Equal scores: the earlier sentence wins.
6. The quoted sentences are longer than the limit: cut at a word, ending with `…`, as today.
7. Same page cited through two pieces (`[1][2]`): the best sentence from either piece.
8. `[n]` markers and punctuation in the answer don't count as shared words.

**Requirements**
1. The quote is always text copied from the piece, never words from the LLM.
2. Matching ignores case and punctuation; words shorter than 3 letters don't count (`a`, `is`, `of`).
3. Numbers count 3 times as much as a word. Bengali digits ০-৯ are read as 0-9; the commas inside numbers stay (`3,500`).
4. At most 2 sentences, together no longer than `QUOTE_CHARS` (120) before cutting.
5. Pure text work, no model: the same answer and piece always give the same quote.

**Decisions for you**
1. **Match by shared words and numbers** (recommended): simple, instant, no model, and numbers are what you check. Other option: compare meaning with BGE-M3 (works across languages for words too, but needs the 4 GB model inside `show.py` and is weaker at telling `2,000` from `3,500`).
2. **Up to 2 sentences** (recommended), so both prices in the rent example show. Other option: only the single best sentence.
3. **Compare with the whole answer** (recommended). Other option: only the answer sentence that carries that `[n]` (more exact when one answer cites several pieces, but it needs splitting the answer into sentences too).
4. **Numbers count 3×** (recommended); words 1×.

**Out of scope**
- Marking that the quote is an excerpt (a `…` at the start when it isn't the first sentence).
- Highlighting the matched words.
- Translating between languages to match words.

Approved by user: ✅ 2026-12-21, all 4 decisions as suggested (shared words and numbers, up to 2 sentences, whole answer, numbers 3×)

## 2. Tests

Test file: `tests/test_show.py`: 12 new tests, and 2 step 8 tests whose expected quote changes with the new rule.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_8b_c1_fact_in_the_middle_is_quoted` | C1 | ❌ | ✅ |
| `test_8b_c2_bengali_digits_match_english_numbers` | C2, R3 | ❌ | ✅ |
| `test_8b_c4_two_sentences_with_numbers_in_reading_order` | C4 | ❌ | ✅ |
| `test_8b_c3_nothing_shared_falls_back_to_the_start` | C3 | ❌ | ✅ |
| `test_8b_c5_equal_scores_earlier_sentence_wins` | C5 | ❌ | ✅ |
| `test_8b_c6_long_sentence_cut_at_a_word` | C6 | ❌ | ✅ |
| `test_8b_r4_second_sentence_only_if_both_fit` | R4 | ❌ | ✅ |
| `test_8b_c7_best_sentence_from_any_piece_on_the_page` | C7 | ❌ | ✅ |
| `test_8b_c8_citation_markers_are_not_numbers` | C8 | ❌ | ✅ |
| `test_8b_r2_short_words_ignored` | R2 | ❌ | ✅ |
| `test_8b_r2_case_ignored` | R2 | ❌ | ✅ |
| `test_8b_rent_answer_end_to_end` (the real run that started 8b) | C1, C2, C4 | ❌ | ✅ |
| `test_c1_r1_answer_then_sources` (step 8, expected quote now the matching sentence only) | C1 | ❌ | ✅ |
| `test_c5_same_page_listed_once_with_both_numbers` (step 8, expected quote now "Late payment is not allowed.") | C7 | ❌ | ✅ |

R1 (copied text only) is checked by every test above: each expected quote is text from the piece.

Red run (2026-12-21), with a throwaway `best_quote` stub removed right after: 14 fail; the other 9 step 8 tests still pass.

## 3. Game plan 🔒

**Approach:** all in `answer/show.py`, no model. `format_answer` calls `best_quote(texts of the pieces on that page, answer text)` instead of `quote(first piece text)`.

```
answer text → remove [n] markers → terms: numbers (Bengali digits → 0-9) and words (3+ letters, lower case)
each piece on the page → split_sentences (step 2) → terms per sentence
score = 3 × shared numbers + shared words
best score 0          → quote(start of first piece)              (as today)
else best sentence    (ties: earlier)
   + second sentence  if it shares a number and both fit in QUOTE_CHARS (reading order, " … ")
→ quote(...) cuts at a word if still too long
```

**Functions** (in `answer/show.py`)
- `best_quote(texts: list[str], answer: str, limit: int = config.QUOTE_CHARS) -> str`: the flow above.
- `terms(text: str) -> tuple[set[str], set[str]]`: (numbers, words). Splits on spaces, strips punctuation from both ends of each token (`।` `.` `,` `:` `;` `!` `?` `"` `'` `(` `)`), translates `০-৯` to `0-9`. A token of digits with `,` or `.` inside (`3,500`, `3.50`) is a number; any other token of 3+ characters is a word.
- `format_answer`: `quote(piece.text)` → `best_quote([texts of the group], answer.text)`; nothing else changes.
- `quote` stays as it is (used for cutting and the fallback).
- `split_sentences` is reused from `ingest/chunk.py`.

**Settings added to `config.py`**
- None. Weight 3 for numbers is a constant in `show.py`, `NUMBER_WEIGHT = 3`.

**Risks and open questions**
- Words like `taka`/`টাকা` or `room`/`রুম` don't match across languages; numbers do. Bengali answers over English pieces without numbers fall back to the start, as today.
- A common word shared with an unrelated sentence (`month`, `hostel`) can win when the real sentence shares nothing. Numbers outweigh it whenever the answer has one.
- `10th` is a word, not a number (`10th` ≠ `10`). Fine for now; step 9 will show if dates need more.

Approved by user: ✅ 2026-12-21

## 4. Implementation notes

- Built as planned: `best_quote` and `terms` in `answer/show.py`, `NUMBER_WEIGHT = 3`, `split_sentences` reused from `ingest/chunk.py`. `format_answer` passes the texts of every piece on that page and the answer text; nothing else in it changed.
- `quote` still does the cutting and the fallback.
- No setting added to `config.py`.

## 5. Result

- `pytest`: 204 passed with `ASKDOC_LIVE=1` (12 new, 2 step 8 tests with the new expected quote)
- `ruff check`: clean, `ruff format`: clean
- Real run (`python -m askdoc.main -q`, threshold 0.40):

```
> what is the rent
The rent for a single room is 3,500 taka per month, and for a shared room it is 2,000 taka per month [2].
Sources:
[2] sample_long.pdf, page 1 (Hostel Rules): "সিঙ্গেল রুম: মাসিক ৩,৫০০ টাকা … Shared room: 2,000 taka per month"

> When is the scholarship paid?
The scholarship is paid on the 10th of each month [1].
Sources:
[1] sample_clean.pdf, page 1 (Payment): "Payment is made on the 10th of each month."

> বৃত্তির পরিমাণ কত?
বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা [1]।
Sources:
[1] sample_clean.pdf, page 1 (Payment): "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।"

> Who is the hostel provost?
Dr. Rahman [1]
Sources:
[1] sample_long.pdf, page 1 (Hostel Rules): "The hostel provost is Dr. Rahman, who meets students on Sunday and Tuesday."
```

Before 8b, the rent and provost answers quoted the curfew rule (the start of the Hostel Rules piece), and the scholarship date was cut off after the amount.
