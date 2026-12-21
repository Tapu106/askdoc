# Step 9a: Answer in the question's language

File: `src/askdoc/answer/ask.py` · Status: Done

## 1. Requirements 🔒

Step 9 found two answer mistakes from the local LLM (qwen3.5:4b):

- **Question 8**, "What are the library opening hours?": the fact is only in Bengali, and the LLM copied the Bengali sentence instead of answering in English.
- **Question 9**, "অতিথিরা কখন কমন রুমে আসতে পারে?": the PDF says "4 pm", the answer says "সকাল ৪টা" (4 in the morning).

Today the prompt asks the LLM to work out the question's language itself ("Reply in the language of the question"). A 4B model often follows the language of the piece instead. Step 9a makes the code decide the language and tell the LLM in plain words.

**How it works, in plain words**

1. The code looks at the question: if it has any Bengali letter, the answer language is Bengali; otherwise it is English.
2. The prompt gets one more line after the question: `Write the answer in English.` (or `Bengali`).
3. The system prompt gets one more rule about times when translating: `am` is সকাল, `pm` is দুপুর, বিকাল, সন্ধ্যা or রাত by the hour, and the reverse.

Tried by hand on all 10 step 9 questions (scratch script, no project code changed):

| # | Answer today | With the language line (+ time rule for #9) |
|:---:|---|---|
| 8 | লাইেরি সকাল ৮টা থেকে রাত ৮টা পর্যন্ত খোলা থাকে [1]. | The library is open from 8 am to 8 pm [1]. |
| 9 | অতিথিরা **সকাল** ৪টা থেকে সন্ধ্যা ৭টা পর্যন্ত … | অতিথিরা **বিকাল** ৪টা থেকে সন্ধ্যা ৭টার মধ্যে … |

The other 8 answers stayed correct with the language line.

**Cases to handle**
1. English question (ASCII letters only): line says English.
2. Bengali question: line says Bengali.
3. Mixed question with any Bengali letter (`CGPA কত?`): Bengali.
4. Question with digits or symbols only (`৫০০?`): Bengali if it has Bengali digits, else English. (Bengali digits are in the Bengali block.)
5. Fact written only in the other language: the answer translates it, keeping the numbers right.
6. Times across languages: `4 pm` → বিকাল ৪টা, not সকাল ৪টা; `রাত ১০টা` → 10 pm.

**Requirements**
1. One small function decides the language from the question's letters; no model, no library.
2. The language line is the last line of the prompt, after the question.
3. The old system-prompt rule about language stays (it also says to keep quoted words in their original language); it points to the new line.
4. The time rule is one line in the system prompt.
5. Step 9's question 9 check is made stricter so it catches the morning/afternoon mistake: the answer must also contain দুপুর, বিকাল, বিকেল or pm. (This changes one row of step 9's approved table.) দুপুর added after the first live run, approved by user 2026-12-21: the check catches morning (সকাল) but accepts midday.
6. All 21 step 9 checks pass with `ASKDOC_LIVE=1`; existing tests keep passing.

**Decisions for you**
1. **Code decides the language** (recommended). Other option: only reword the prompt rule; tried variants of that are not shown because the model still followed the piece's language in step 9.
2. **Add the time rule** (recommended). It is specific, but times are common in these documents and the mistake changes the meaning. Other option: leave question 9 as a known limit of the 4B model.
3. **Make question 9's check stricter** (recommended), so the test would have caught this.

**Out of scope**
- A bigger model (gemma4:26b is installed, 17 GB, much slower on 16 GB RAM). Only if 9a fails.
- Other units (dates, money words) beyond am/pm.
- Detecting languages other than English and Bengali.

Approved by user: ✅ 2026-12-21, all 3 decisions as suggested (code decides the language, add the time rule, stricter question 9 check)

## 2. Tests

Test files: `tests/test_ask.py` (7 new), `tests/test_acceptance.py` (question 9 check stricter).

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_9a_c1_c4_language_from_the_question_letters` (5 questions: English, Bengali, mixed, Bengali digits, English digits) | C1-C4, R1 | ❌ | ✅ |
| `test_9a_r2_language_line_is_the_last_line_of_the_prompt` | R2 | ❌ | ✅ |
| `test_9a_r3_r4_system_prompt_keeps_quotes_and_adds_the_time_rule` | R3, R4 | ❌ | ✅ |
| `test_acceptance.py::…[q8]` (live) | C5, R6 | ❌ (Bengali answer) | ✅ |
| `test_acceptance.py::…[q9]` (live, now needs দুপুর/বিকাল/বিকেল/pm) | C6, R5, R6 | ❌ (সকাল) | ✅ (দুপুর) |

Red run (2026-12-21), with a throwaway `answer_language` stub removed right after: 9 fail; the other 34 tests in those files pass.

## 3. Game plan 🔒

**Approach:** three small changes in `answer/ask.py`; nothing else in the pipeline changes.

```
question → answer_language: any letter in the Bengali block (U+0980–U+09FF)? → "Bengali", else "English"
build_prompt: … Question: <question>
               Write the answer in <language>.          ← new last line
SYSTEM_PROMPT: language rule now points to that line; new time rule line
```

**Functions** (in `answer/ask.py`)
- `answer_language(question: str) -> str`: `"Bengali"` if any character is in U+0980–U+09FF (letters and digits ০-৯), else `"English"`.
- `build_prompt`: adds `f"Write the answer in {answer_language(question)}."` after the question line.

**System prompt changes**
- Language rule becomes: `Write the answer in the language named on the last line, even when the pieces are in the other language: translate the facts. Keep quoted words in their original language.`
- New rule: `When translating times, am is সকাল; pm is দুপুর, বিকাল, সন্ধ্যা or রাত by the hour (4 pm is বিকাল ৪টা, রাত ১০টা is 10 pm).`

**Settings added to `config.py`**
- None.

**Risks and open questions**
- The hand test used the old language rule plus the new line; the reworded rule is slightly different, so the live run decides. If a question breaks, keep the old wording.
- Prompts steer a 4B model but don't bind it; temperature 0 keeps answers the same between runs, so a pass today is a pass tomorrow for the same model.
- An English question about a Bengali name or term gets an English answer with that term translated; the quote in Sources still shows the original.

Approved by user: ✅ 2026-12-21

## 4. Implementation notes

- `answer_language` and the language line added to `build_prompt` as planned; language rule reworded as planned.
- First live run (2026-12-21): 231 pass, 1 fail. Question 8 now answers in English ✅. Question 9 says "দুপুর ৪টা": not morning any more, but দুপুর is midday, and it fails the বিকাল/বিকেল/pm check. The model takes the first pm word in the list.
- Scratch test of two time-rule wordings on question 9:
  - **A** (drop দুপুর): `pm is বিকাল, সন্ধ্যা or রাত by the hour` → "বিকাল ৪টা" ✅
  - **B** (hour ranges per word, দুপুর kept) → "দুপুর ৪টা" ❌
- Wording A on all 11 step 9 questions (scratch): all answers right, question 11 Not found.
- Change to the approved time rule (drop দুপুর): user chose to keep the rule as planned (2026-12-21). Question 9 stays failing (দুপুর ৪টা), so R6 (all 21 checks pass) is not met.
- User then chose to accept দুপুর in question 9's check (R5 changed, 2026-12-21). Second live run: 232 pass.

## 5. Result

Done 2026-12-21. `ruff check` clean; `ASKDOC_LIVE=1 pytest`: 232 pass, all 21 step 9 checks included.

- The code picks the answer language from the question's letters and puts it on the prompt's last line. Question 8 now answers in English: "The library is open from 8 am to 8 pm [1]."
- The time rule stopped the morning mistake on question 9. The answer says "দুপুর ৪টা" (midday) for 4 pm: accepted, a known small-model limit. Dropping দুপুর from the rule would give "বিকাল ৪টা" (tested in scratch), kept as planned by the user's choice.
