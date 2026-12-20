# Step 5: Embed question

File: `src/askdoc/store/embed.py` (one new function) · Status: Done ✅

## 1. Requirements 🔒

Turn the user's question into a vector with the same model and rules as the pieces (step 3), so it can be compared with the saved vectors. The question is cleaned the same way the PDF text was: trimmed and NFC-normalized.

**Example.** Real scores, `sample_clean.pdf` pieces against questions (higher = closer):

| Question | Eligibility | Payment | Renewal |
|---|---:|---:|---:|
| How much is the scholarship per month? | 0.45 | **0.67** | 0.54 |
| বৃত্তি কত টাকা মাসে? | 0.46 | **0.77** | 0.60 |
| What CGPA do I need? | **0.66** | 0.40 | 0.59 |
| scholarship নবায়ন কখন করতে হয়? (mixed) | 0.45 | 0.54 | **0.67** |
| What is the capital of France? (not in PDF) | 0.24 | 0.20 | 0.25 |
| britti koto taka? (Banglish) | 0.29 | 0.27 | 0.29 |

The right piece wins for English, Bengali and mixed questions. A question the PDF can't answer scores low everywhere, which step 6's not-found threshold will use. Banglish scores as low as an unrelated question.

**Cases to handle**
1. English, Bengali or mixed question: one vector each, same model as the pieces.
2. Empty or whitespace-only question: error, no model call. The caller (step 8) asks again.
3. Extra spaces, tabs, line breaks: collapsed to single spaces before embedding.
4. Same letters typed in a different Unicode form (decomposed Bengali vowel signs): normalized to NFC, so it gives the same vector as the NFC form.
5. Question longer than the limit: error naming the token count and the limit, no model call.
6. Banglish (Bengali in Latin letters): embedded like any text, no special handling. Results are weak (see example).
7. Question finds its piece: for the sample questions above, the expected piece scores highest.

**Requirements**
1. `embed_question(question) -> vector`: 1024 numbers, length 1, float32, one dimension (not a 1-row table).
2. Uses `config.EMBED_QUERY_PREFIX` (empty for BGE-M3) and the same `embed_texts` as pieces, so model and normalizing are shared.
3. The question text is cleaned (NFC, trimmed, spaces collapsed) before the prefix is added and before tokens are counted.
4. Question length limit in `config.py`, counted with the same tokenizer as pieces.
5. Errors are a `ValueError` with a short message, so step 8 can show it and ask again.

**Decisions for you**
1. **Place: a new function in `store/embed.py`** (recommended). Same model, same job, about 10 lines. The other option is a new file `store/question.py`.
2. **Too-long question: refuse with an error** (recommended), limit 300 tokens, the same as a piece (about 150 English words, 100 Bengali words). The plan doc said "trim", but trimming silently drops part of the question. The other option is to cut it at the limit.
3. **Banglish: out of scope for v1** (recommended, matches the plan doc's default). It runs, gives weak results, and step 6's threshold will mostly answer "Not found". Supporting it needs transliteration first, a later upgrade.
4. **No command for this step** (recommended). A question vector alone tells you nothing; step 6 adds the search-only command that shows the question against the pieces. The tests check the example table above.

**Out of scope**
- Comparing with saved pieces, ranking, the not-found threshold, the model-mismatch check against the database (all step 6).
- Asking again on an empty question (step 8 does that, using the error from here).
- Spelling correction, transliteration, question rewriting.

Approved by user: ✅ 2026-12-20, all 4 decisions as suggested (function in embed.py, refuse over 300 tokens, Banglish out of scope, no command)

## 2. Tests

Test file: `tests/test_question.py`

Tests marked *real* load BGE-M3 from the cache. The others use a fake `embed_texts`.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r4_question_limit_in_config` | R4 | ❌ | ✅ |
| `test_r2_query_prefix_goes_first` | R2 | ❌ | ✅ |
| `test_r1_returns_one_vector_not_a_table` | R1 | ❌ | ✅ |
| `test_c2_r5_empty_question_is_an_error` (3 inputs) | C2, R5 | ❌ | ✅ |
| `test_c3_spaces_and_line_breaks_collapsed` | C3 | ❌ | ✅ |
| `test_c4_decomposed_bengali_becomes_nfc` | C4 | ❌ | ✅ |
| `test_c5_r5_too_long_question_is_an_error` | C5, R5 | ❌ | ✅ |
| `test_r3_tokens_counted_after_cleaning` | R3 | ❌ | ✅ |
| `test_r1_real_vector_has_length_one` (real) | R1 | ❌ | ✅ |
| `test_c1_c7_question_finds_its_piece` (real, 4 questions) | C1, C7 | ❌ | ✅ |
| `test_c6_banglish_is_embedded_without_error` (real) | C6 | ❌ | ✅ |

Red run (2026-12-20), against a throwaway stub appended to `embed.py` and removed right after: 16 of 16 fail (parametrized tests count once per input).

## 3. Game plan 🔒

**Approach:** clean the question, check it, then reuse `embed_texts` from step 3 with the query prefix and take the single row out.

```
question → NFC → collapse whitespace → empty?        → ValueError("empty question")
                                     → too many tokens? → ValueError("question has N tokens, over the limit of 300")
                                     → embed_texts([prefix + question])[0]
```

**Functions** (in `src/askdoc/store/embed.py`)
- `embed_question(question: str) -> np.ndarray`:
  - `text = " ".join(unicodedata.normalize("NFC", question).split())` (`split()` with no argument splits on any run of spaces, tabs and line breaks, and drops them at both ends)
  - empty → `ValueError("empty question")`
  - `count_tokens(config.EMBED_QUERY_PREFIX + text) > config.QUESTION_MAX_TOKENS` → `ValueError`
  - `return embed_texts([config.EMBED_QUERY_PREFIX + text])[0]`

**Settings added to `config.py`**
- `QUESTION_MAX_TOKENS = 300`

**Risks and open questions**
- The prefix counts toward the 300 tokens. With BGE-M3 it is empty, so no effect.
- The question-finds-its-piece test depends on the real model's scores. The closest gaps are 0.07 (What CGPA: 0.66 vs 0.59) and 0.07 (mixed: 0.67 vs 0.60); a model or chunking change could flip them. That would be a real finding, not a test bug.
- Each `embed_question` call loads the model if it isn't loaded yet (a few seconds). Step 8 loads it once per run.

Approved by user: ✅ 2026-12-20

## 4. Implementation notes

- Built as planned: `embed_question` in `src/askdoc/store/embed.py` (about 10 lines), `QUESTION_MAX_TOKENS = 300` in `config.py`. No change to existing functions.

## 5. Result

- `pytest`: 103 passed (16 new)
- `ruff check`: clean, `ruff format`: clean
- Checked by eye:
  - `"   "` → `ValueError: empty question`.
  - `"What is the rule about this? " * 60` → `ValueError: question has 420 tokens, over the limit of 300`.
  - A question of exactly 300 tokens is accepted (the limit includes 300).
  - `"বৃত্তি কত টাকা মাসে?"` → 1024 float32 numbers, length 1.0.
