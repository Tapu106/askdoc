# Step 6: Find closest pieces

File: `src/askdoc/store/search.py` · Status: Done ✅

## 1. Requirements 🔒

Compare the question's vector with every saved piece and return the closest ones, best first, each with its score, file, page and text. Pieces that score below a threshold are left out. If none is left, the answer is "Not found in the document" without calling the LLM.

**How the score works.** Every vector has length 1, so the score is one multiply-and-add per piece (`vectors @ question`): about 1.0 for the same meaning, about 0.2 for unrelated text. For a few hundred pieces this takes well under a millisecond, so no vector database is needed.

**Measured** on `sample_clean` + `sample_long` (7 pieces), best three scores per question:

| Question | In PDF? | 1st | 2nd | 3rd | Top piece |
|---|:---:|---:|---:|---:|---|
| বৃত্তি কত টাকা মাসে? | yes | 0.77 | 0.60 | 0.51 | Payment |
| When must students return to the hostel? | yes | 0.69 | 0.67 | 0.59 | Hostel Rules |
| লাইব্রেরি কখন খোলে? | yes | 0.69 | 0.50 | 0.44 | Library |
| How much is the scholarship per month? | yes | 0.67 | 0.54 | 0.51 | Payment |
| What CGPA do I need? | yes | 0.66 | 0.59 | 0.48 | Eligibility |
| Can guests stay overnight? | yes | 0.66 | 0.57 | 0.48 | Hostel Rules |
| What is the hostel seat rent? | yes | 0.61 | 0.55 | 0.49 | Hostel Rules |
| Is there a swimming pool? | no, but close topic | 0.46 | 0.42 | 0.42 | Library |
| What is the parking fee for cars? | no, but close topic | 0.45 | 0.45 | 0.41 | Hostel Rules |
| How do I bake a cake? | no | 0.34 | 0.30 | 0.30 | Eligibility |
| britti koto taka? (Banglish) | yes, but out of scope | 0.29 | 0.29 | 0.28 | Renewal |
| What is the capital of France? | no | 0.25 | 0.24 | 0.24 | Renewal |

Questions the PDF answers score 0.61-0.77 at the top. Unrelated ones score 0.25-0.34. The risky zone is a question on the PDF's topic that it doesn't answer (pool, parking): 0.45-0.46. A threshold of **0.55** keeps every right answer and drops those. Step 7's LLM is the second guard: it must still say "Not found" if the kept pieces don't hold the answer.

**Cases to handle**
1. Question answered by the PDF: its piece is first.
2. Cross-language: English question with a Bengali answer and the reverse both find the piece.
3. Nothing relevant: every score below the threshold, empty result.
4. Fewer saved pieces than 5: return what passes, no error.
5. Several files saved: all searched together; each result says which file.
6. No files saved: short error "no files saved, add a PDF first".
7. Database built with another model than `config.EMBED_MODEL`: refuse to search, say a re-embed is needed. Comparing vectors from two models gives meaningless scores.
8. Empty or too-long question: the error from step 5, no search.
9. Exact numbers or codes ("clause 4.2"): meaning search can miss them. Accepted for v1; keyword search is the later fix.

**Requirements**
1. Return at most `config.SEARCH_TOP_K` (5) results, best score first.
2. Each result: score, and the piece (file, page, piece number, heading, text).
3. Keep only results with score ≥ `config.SEARCH_THRESHOLD` (0.55). Both settings in `config.py`; the threshold is retuned on the 11 test questions in step 9.
4. Same question and same database give the same results in the same order. Equal scores keep reading order.
5. Uses `load_pieces` (step 4) and `embed_question` (step 5). No new copy of either.
6. A search-only command, `python -m askdoc.store.search "<question>"`, shows the top 5 with score, file, page, heading and the first words of the text, marks which pass the threshold, and ends with either the number kept or "Not found in the document". No LLM call.

**Decisions for you**
1. **Threshold per piece** (recommended): each piece must score ≥ 0.55 to be kept, so weak pieces never reach the LLM. The other option is to check only the best score, then pass all top 5 even if the rest are weak.
2. **Starting threshold 0.55** (recommended), from the table above. Retuned in step 9.
3. **Overlapping pieces: keep both** (recommended). The plan doc said "drop the near-duplicate", but neighbour pieces share only one sentence and score 0.67-0.72 against each other, nowhere near duplicates. Step 8 already lists each page once.
4. **Command shows all top 5, marked** (recommended), including those below the threshold, so you can see how close they came while tuning. Report file not needed: the output is 6-7 lines.

**Out of scope**
- Keyword search (BM25), reranking, small-to-big (later upgrades in the plan doc).
- Choosing the final threshold (step 9, on the 11 test questions).
- The LLM answer (step 7) and the final source list (step 8).

Approved by user: ✅ 2026-12-20, all 4 decisions as suggested (threshold per piece, start at 0.55, keep overlapping pieces, command shows all top 5 marked)

## 2. Tests

Test file: `tests/test_search.py`

Fake tests save hand-made 4-number vectors, so every score is known exactly. Tests marked *real* use BGE-M3.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r1_r3_settings_in_config` | R1, R3 | ❌ | ✅ |
| `test_r1_r2_best_first_with_score_and_piece` | R1, R2 | ❌ | ✅ |
| `test_r1_at_most_top_k` | R1 | ❌ | ✅ |
| `test_r3_pieces_below_threshold_left_out` | R3 | ❌ | ✅ |
| `test_r3_score_equal_to_threshold_is_kept` | R3 | ❌ | ✅ |
| `test_c3_nothing_relevant_gives_empty_result` | C3 | ❌ | ✅ |
| `test_c4_fewer_pieces_than_top_k` | C4 | ❌ | ✅ |
| `test_r4_equal_scores_keep_reading_order` | R4 | ❌ | ✅ |
| `test_c5_several_files_searched_together` | C5 | ❌ | ✅ |
| `test_c6_no_files_saved` | C6 | ❌ | ✅ |
| `test_c7_other_model_refused` | C7 | ❌ | ✅ |
| `test_c8_bad_question_raises_step5_error` | C8 | ❌ | ✅ |
| `test_c1_c2_real_question_finds_its_piece` (real, 6 questions) | C1, C2, R5 | ❌ | ✅ |
| `test_c3_real_question_not_in_pdf_finds_nothing` (real, 3 questions) | C3 | ❌ | ✅ |
| `test_r6_command_shows_top_pieces_and_verdict` (real) | R6 | ❌ | ✅ |
| `test_r6_command_errors` | R6, C6 | ❌ | ✅ |

C9 (exact numbers) is accepted as a known limit, not tested.

Red run (2026-12-20), against a throwaway stub deleted right after: 23 of 23 fail (parametrized tests count once per question).

## 3. Game plan 🔒

**Approach:** load all saved pieces and vectors, check the database first (empty, wrong model), then embed the question, score every piece with one `vectors @ question`, sort high to low, keep the top 5. `search` then drops those under the threshold. The checks come before embedding, so an empty database or wrong model fails fast without loading the model.

```
load_pieces(conn) → none?           → SearchError("no files saved, add a PDF first")
                  → other model?    → SearchError("... re-embed ...")
embed_question(question)            (step 5: empty or too long → ValueError)
scores = vectors @ question
order  = stable sort, best first, first 5          → top_pieces
keep score ≥ 0.55                                  → search
```

**File:** `src/askdoc/store/search.py`

**Functions**
- `class SearchError(Exception)`: empty database, wrong model.
- `@dataclass(frozen=True) Result`: `score: float`, `piece: Piece`.
- `top_pieces(conn, question: str) -> list[Result]`: the flow above without the threshold. The command uses it to show near misses.
- `search(conn, question: str) -> list[Result]`: `top_pieces` filtered to `score >= config.SEARCH_THRESHOLD`. Steps 7-8 use this one.
- Order: `np.argsort(-scores, kind="stable")`, so equal scores stay in reading order (file, then piece number, as `load_pieces` returns them).
- `main(argv) -> int`: one argument, the question. Usage → exit 2. `SearchError` or `ValueError` → `error: ...`, exit 1. Output, one line per top piece then a verdict:
  ```
  0.77  pass   sample_clean.pdf  page 1  Payment      বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। Payment is made on…
  0.60  pass   sample_clean.pdf  page 3  Renewal      বৃত্তি প্রতি বছর নবায়ন করতে হবে। Renewal requires…
  0.51  below  sample_clean.pdf  page 1  Eligibility  ন্যূনতম সিজিপিএ ৩.৫০ থাকতে হবে। Applicants must be…
  kept 2 of 3 pieces (threshold 0.55)
  ```
  or `Not found in the document` as the last line when none passes. Text cut to 60 characters, line breaks shown as spaces.

**Settings added to `config.py`**
- `SEARCH_TOP_K = 5`
- `SEARCH_THRESHOLD = 0.55`

**Risks and open questions**
- The real-model tests use measured scores; the narrowest pass is "What is the hostel seat rent?" at 0.61 (not in the tests) and the closest miss "swimming pool" at 0.46, both near 0.55. A model or chunking change can move them. Step 9 retunes.
- Running `search` before any `add` creates an empty `data/askdoc.db` (the shared `connect` makes it). Harmless; the error says to add a PDF.
- The command loads the model on every run (a few seconds). Step 8's question loop will load it once.

Approved by user: ✅ 2026-12-20

## 4. Implementation notes

- Built as planned: `src/askdoc/store/search.py`, `SEARCH_TOP_K` and `SEARCH_THRESHOLD` in `config.py`. No change to earlier files.
- The command pads file names and headings so the columns line up.
- Scores print with 2 decimals, so a score like 0.548 shows as `0.55  below`. The pass/below mark is the real comparison.

## 5. Result

- `pytest`: 126 passed (23 new). Full suite about 90 s, most of it model loading.
- `ruff check`: clean, `ruff format`: clean
- Checked by eye, offline, in a scratch folder with `sample_clean` and `sample_long` saved:
  - Before any add: `error: no files saved, add a PDF first`.
  - `বৃত্তি কত টাকা মাসে?`: Payment 0.77 and Renewal 0.60 pass, 3 below, `kept 2 of 5 pieces (threshold 0.55)`.
  - `What is the hostel seat rent?`: Hostel Rules 0.61 and 0.55 pass. Narrow: the second passed just at the line.
  - `Is there a swimming pool?`: best 0.46, `Not found in the document`.
  - `"   "`: `error: empty question`.
