# Step 9: Acceptance: 11 test questions

File: `tests/test_acceptance.py` · Status: Done

## 1. Requirements 🔒

v1 is done when all 11 questions pass (from the plan). Each question has an expected file and page. It is run twice: first search only (did the right page come back?), then the full pipeline with the LLM (did the answer cite it?).

This step builds no new feature. It writes the 11 questions as tests, runs them, and records what passes and what fails. A failing question is a finding, not something to hide: we pick the fix from the plan's "later upgrades" list in a follow-up step.

**The 11 questions** (all facts checked against the saved pieces)

| # | Question | Language: question → answer in PDF | Expected file, page | Key fact |
|:---:|---|---|---|---|
| 1 | How many books can a student borrow? | EN → EN | sample_long.pdf, 2 | 3 |
| 2 | Which days does the hostel provost meet students? | EN → EN | sample_long.pdf, 1 | Sunday, Tuesday |
| 3 | On which day of the month is the scholarship paid? | EN → EN | sample_clean.pdf, 1 | 10 |
| 4 | বৃত্তির পরিমাণ কত? | BN → BN | sample_clean.pdf, 1 | ৫,০০০ |
| 5 | হোস্টেলে প্রবেশের শেষ সময় কখন? | BN → BN | sample_long.pdf, 1 | ১০ |
| 6 | বৃত্তি কত দিন পর পর নবায়ন করতে হয়? | BN → BN | sample_clean.pdf, 3 | বছর |
| 7 | How much is the scholarship application fee? | EN → BN | sample_clean.pdf, 1 | 500 |
| 8 | What are the library opening hours? | EN → BN | sample_long.pdf, 2 | 8 |
| 9 | অতিথিরা কখন কমন রুমে আসতে পারে? | BN → EN | sample_long.pdf, 1 | ৪ or 4, ৭ or 7, and দুপুর, বিকাল, বিকেল or pm (added in step 9a, approved 2026-12-21) |
| 10 | আবেদনকারীদের কি পূর্ণকালীন ছাত্র হতে হবে? | BN → EN | sample_clean.pdf, 1 | (none, yes/no) |
| 11 | Is there a swimming pool in the hostel? | EN → not in PDF | none | reply is exactly "Not found in the document" |

"Answer in PDF" means where the fact is written. For #7 and #8 it is only in Bengali; for #9 and #10 only in English. That is the cross-language test the plan asks for.

**Cases to handle**
1. Search only: the expected page is among the top 5 pieces that pass the threshold.
2. Full pipeline: the expected file and page appear in the Sources lines.
3. The key fact appears in the answer. Bengali and English digits count as the same (`৫০০` = `500`).
4. The answer is in the question's language: a Bengali question gets Bengali letters in the answer, an English question gets an answer that is mostly Latin letters. Quotes in Sources don't count.
5. Question 11: the reply is exactly "Not found in the document", with no Sources.
6. A question fails: the test shows which rule failed (page not found, not cited, fact missing, wrong language) and the score of the expected page.

**Requirements**
1. Tests build their own database in a temp folder from `samples/sample_clean.pdf` and `samples/sample_long.pdf`. `data/askdoc.db` is never touched.
2. Search-only tests use the real BGE-M3 model and run in every `pytest`, like the step 6 real-model tests.
3. Full-pipeline tests call the real local Ollama and run only with `ASKDOC_LIVE=1`, like the step 7 live tests.
4. The 11 questions live in one list at the top of the test file, one row per question with the columns above.
5. The result table (pass/fail per question, best score, score of the expected page, the answer's first line) is recorded in this step file.
6. The threshold (0.40) is checked against the scores, not changed in this step unless you say so: the result notes the lowest score of a real answer and the highest score of question 11.
7. No change to the pipeline code in this step. If a question fails, we stop, look at it together, and fix it in a new step.

**Decisions for you**
1. **The 11 questions above** (recommended), or change any of them.
2. **Check the key fact and the answer language too** (recommended), not only the page citation (the plan's pass rule). Without them, a wrong answer that cites the right page passes.
3. **Pytest only** (recommended): `pytest tests/test_acceptance.py -v` shows each question. Other option: also a command that prints the result table.

**Out of scope**
- Fixing failures (BM25 keyword search, reranker, small-to-big): a later step, only for a question that fails.
- Judging answer quality beyond page, key fact and language.
- `sample_problems.pdf` (broken on purpose, not for Q&A).

Approved by user: ✅ 2026-12-21, all 3 decisions as suggested (these 11 questions, check key fact and language, pytest only)

## 2. Tests

Test file: `tests/test_acceptance.py`. The 10 questions with a page are parametrized (`q1` … `q10`).

| Test | Checks requirement or case | Result |
|------|----------------------------|:---:|
| `test_c1_expected_page_is_kept_by_search[q1-q10]` | C1, R1, R2 | ✅ 10 of 10 |
| `test_c2_c3_c4_answer_cites_page_with_fact_in_question_language[q1-q10]` | C2, C3, C4, C6, R3 | ❌ 9 of 10 (q8: wrong language); ✅ 10 of 10 after step 9a |
| `test_c5_question_11_not_in_pdf` | C5 | ✅ |

These tests check code that already exists, so there was no "fail before code" run: the first run is the acceptance result (2026-12-21, `ASKDOC_LIVE=1`, threshold 0.40, qwen3.5:4b).

**Result per question**

| # | Lang | Best score | Expected page: score, rank | Answer (first line) | Result |
|:---:|---|:---:|:---:|---|:---:|
| 1 | EN → EN | 0.68 | 0.68, #1 | Students may borrow up to 3 books [1]. | ✅ |
| 2 | EN → EN | 0.66 | 0.66, #1 | The hostel provost meets students on Sunday and Tuesday [1]. | ✅ |
| 3 | EN → EN | 0.65 | 0.65, #1 | The scholarship is paid on the 10th of each month [1]. | ✅ |
| 4 | BN → BN | 0.70 | 0.70, #1 | বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা [1]। | ✅ |
| 5 | BN → BN | 0.66 | 0.66, #1 | রাত ১০টা [1] | ✅ |
| 6 | BN → BN | 0.66 | 0.66, #1 | বৃত্তি প্রতি বছর নবায়ন করতে হয় [1]। | ✅ |
| 7 | EN → BN | 0.67 | 0.67, #1 | The scholarship application fee is 500 taka [1]. | ✅ |
| 8 | EN → BN | 0.71 | 0.71, #1 | লাইেরি সকাল ৮টা থেকে রাত ৮টা পর্যন্ত খোলা থাকে [1]. | ❌ language |
| 9 | BN → EN | 0.54 | 0.54, #1 | অতিথিরা সকাল ৪টা থেকে সন্ধ্যা ৭টা পর্যন্ত কমন রুমে আসতে পারে [1]। | ✅ (see finding 3) |
| 10 | BN → EN | 0.62 | 0.62, #1 | হ্যাঁ, আবেদনকারীরা পূর্ণকালীন শিক্ষার্থী হতে হবে [1]. | ✅ |
| 11 | not in PDF | 0.57 | n/a | Not found in the document | ✅ |

**Findings**
1. **Search is right every time:** all 10 expected pages rank #1.
2. **Question 8 fails, the same way on every run** (temperature 0): asked in English, the LLM copies the Bengali sentence instead of answering in English. It also copies the PDF reading flaw `লাইেরি`. Search, citation and fact are right; only the language is wrong.
3. **Question 9 passes but is partly wrong:** the PDF says guests may visit "between 4 pm and 7 pm"; the answer says "সকাল ৪টা" (4 in the morning). The test only checks the digits, so it misses this. The small model mistranslated pm.
4. **The threshold can't separate real answers from question 11:** the lowest real answer scores 0.54 (q9), while question 11 scores 0.57 (the words "in the hostel" pull it close to Hostel Rules). At the old 0.55, question 9 would have been "Not found" and question 11 would still have reached the LLM. The LLM is what says "not found" for question 11. 0.40 stays.

## 3. Game plan 🔒

**Approach:** no new pipeline code. Step 9 only runs `tests/test_acceptance.py`; the fixes its first run asked for were done in step 9a (language line, time rule). Implementing step 9 means rerunning all 21 checks live and recording the answers.

**Functions**
- None added. The tests call `main.ask`, the same path as the command line.

**Settings added to `config.py`**
- None. Threshold stays 0.40 (finding 4).

**Risks and open questions**
- The live checks depend on qwen3.5:4b. A different model or Ollama version can change the answers; rerun step 9 after any model change.
- Question 9's check accepts দুপুর ৪টা for 4 pm (step 9a choice); it catches the morning mistake only.

Approved by user: ✅ 2026-12-21

## 4. Implementation notes

- No pipeline code in this step. The fixes went into step 9a: the code names the answer language on the prompt's last line, and a time rule covers am/pm.
- Question 9's check was made stricter in step 9a: the answer must also say দুপুর, বিকাল, বিকেল or pm.
- Second run (2026-12-21, `ASKDOC_LIVE=1`, threshold 0.40, qwen3.5:4b): all 21 checks pass; full suite 232 pass.

## 5. Result

Done 2026-12-21. All 21 checks pass. Version 1 meets its acceptance test.

Final answers (search scores unchanged from the first run):

| # | Lang | Answer (first line) | Result |
|:---:|---|---|:---:|
| 1 | EN → EN | A student may borrow up to 3 books [1]. | ✅ |
| 2 | EN → EN | The hostel provost meets students on Sunday and Tuesday [1]. | ✅ |
| 3 | EN → EN | The scholarship is paid on the 10th of each month [1]. | ✅ |
| 4 | BN → BN | বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা [1]। | ✅ |
| 5 | BN → BN | হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা [1]। | ✅ |
| 6 | BN → BN | বৃত্তি প্রতি বছর নবায়ন করতে হয় [1]। | ✅ |
| 7 | EN → BN | The scholarship application fee is 500 taka [1]. | ✅ |
| 8 | EN → BN | The library is open from 8 am to 8 pm [1]. | ✅ (fixed in 9a) |
| 9 | BN → EN | অতিথিরা দুপুর ৪টা থেকে সন্ধ্যা ৭টার মধ্যে কমন রুমে আসতে পারে [1]। | ✅ (দুপুর accepted, see 9a) |
| 10 | BN → EN | হ্যাঁ, আবেদনকারীরা পূর্ণকালীন শিক্ষার্থী হতে হবে [1]। | ✅ |
| 11 | not in PDF | Not found in the document | ✅ |

Known limits
- Answers depend on qwen3.5:4b. Rerun this step after changing the model or Ollama.
- Question 9 says দুপুর (midday) for 4 pm: close, not exact.
- Question 11 is caught by the LLM, not the threshold (finding 4).
