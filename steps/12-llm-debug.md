# Step 12: LLM debug lines (raw reply and token counts)

File: `src/askdoc/answer/ask.py`, `src/askdoc/log.py`, `src/askdoc/main.py` · Status: Done

## 1. Requirements 🔒

Let the user see what the LLM really sent back and how many tokens it used, next to the answer askdoc shows. Useful for learning and for checking why an answer came out the way it did.

**How it works, in plain words**

A **token** is the unit an LLM reads and writes: a word piece, about ¾ of an English word; Bengali text uses more tokens per word. **Input tokens** = the rules + the question + the 5 pieces we send. **Output tokens** = what the model writes back. More input tokens means a slower answer; on a paid LLM they also cost money.

Ollama already counts both in every reply (`prompt_eval_count` = input, `eval_count` = output), so nothing has to be counted by askdoc itself.

The **raw reply** is the model's exact text, a small JSON like `{"found": true, "answer": "The library is open 8 am to 8 pm [1].", "cited": [1]}`. askdoc then checks it and turns it into the answer with Sources. Seeing both shows what askdoc kept, changed or threw away.

```
step 7  qwen3.5:4b answered from 2 pieces (1.4 s, 812 tokens in, 46 out)     always
step 7  raw reply: {"found": true, "answer": "The library is open … [1].", "cited": [1]}   --debug only
step 8  1 source
The library is open from 8 am to 8 pm [1].                                     the formatted answer, as today

Sources:
[1] sample_long.pdf, page 2 (Library): "…"
```

**Cases to handle**
1. A normal answer: the step 7 line shows the input and output token counts.
2. `--debug`: one more line after it with the raw reply, exactly as the model sent it.
3. Without `--debug`: no raw reply line.
4. The model says not found: the raw reply still shows with `--debug` (`{"found": false, …}`), then `Not found in the document`.
5. No piece passed the threshold: the LLM is not called, so no token counts and no raw reply; step 7 says `skipped` as today.
6. Raw reply that is not valid JSON or cites a wrong number: the raw line still shows exactly what came back, so the user can see why askdoc said not found.
7. Ollama leaves out a count (an older version): the line says `? tokens` for it instead of failing.
8. A long or multi-line raw reply: shown on one line (line breaks turned into `\n`), so each log entry stays one line.
9. `--quiet`: hides all step lines, the debug line too. `--quiet` and `--debug` together: quiet wins.
10. Both commands that call the LLM get `--debug`: `python -m askdoc.main` and `python -m askdoc.answer.ask`.

**Requirements**
1. The token counts come from the LLM's reply, not counted by askdoc.
2. The step 7 line always shows input and output tokens when the LLM was called.
3. `--debug` adds one `step 7  raw reply: …` line, the reply text unchanged except line breaks.
4. The formatted answer and Sources on stdout do not change.
5. Fakes in tests can give counts too; the `LLM` interface stays one place (`domain.py`).
6. Colors from step 11 apply to the new lines (cyan step label).
7. No new dependency.

**Decisions for you**
1. **Token counts always on the step 7 line** (recommended): short, and useful every time. Other option: only with `--debug`.
2. **Raw reply only with `--debug`** (recommended): it repeats the answer, so it would clutter every run. Other option: always show it.
3. **Don't print the formatted answer a second time in the log** (recommended): it already prints right after the step lines. Other option: a `step 8  formatted: …` debug line too.
4. **Don't show the full prompt sent to the LLM** (recommended for now): it holds all 5 pieces, many lines long. Other option: `--debug` also prints the prompt.

**Out of scope**
- Cost in money (Ollama is free and local).
- Saving debug output to a file (`2> debug.txt` already does it).
- Token counts for the embedding model.

Approved by user: ✅ 2026-12-23, all 4 decisions as suggested (counts always, raw reply only with --debug, no second answer, no prompt)

## 2. Tests

Test file: `tests/test_llm_debug.py`. A fake LLM returns a fixed reply with 812 input and 46 output tokens; Ollama's HTTP call is replaced by a fake that returns a chosen JSON body.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r5_reply_type_in_domain` | R5 | ❌ | ✅ |
| `test_r1_ollama_counts_read_from_its_reply` (`prompt_eval_count`, `eval_count`) | R1 | ❌ | ✅ |
| `test_c7_ollama_without_counts` | C7 | ❌ | ✅ |
| `test_c1_r2_step_7_line_shows_tokens` | C1, R2 | ❌ | ✅ |
| `test_c7_missing_counts_shown_as_question_mark` | C7 | ❌ | ✅ |
| `test_c5_no_pieces_no_tokens_no_raw_reply` | C5 | ❌ | ✅ |
| `test_c2_r3_raw_reply_is_a_debug_line` | C2, R3 | ❌ | ✅ |
| `test_c3_no_raw_reply_without_debug` | C3 | ❌ | ✅ |
| `test_c4_not_found_reply_still_shown` | C4 | ❌ | ✅ |
| `test_c6_broken_reply_shown_exactly` (not JSON; cites a piece not sent) | C6 | ❌ | ✅ |
| `test_c8_multi_line_reply_on_one_line` | C8 | ❌ | ✅ |
| `test_c2_debug_shows_debug_lines` | C2 | ❌ | ✅ |
| `test_c3_debug_off_by_default` | C3 | ❌ | ✅ |
| `test_c9_quiet_wins_over_debug` | C9 | ❌ | ✅ |
| `test_r6_raw_line_gets_the_cyan_label` | R6 | ❌ | ✅ |
| `test_c10_r4_main_debug_flag` (formatted answer the same with and without `--debug`) | C10, R4 | ❌ | ✅ |
| `test_c9_main_quiet_and_debug` | C9 | ❌ | ✅ |
| `test_c10_ask_command_debug_flag` | C10 | ❌ | ✅ |

Changed existing tests: the fake LLMs in `test_ask.py` and `test_log.py` return a `Reply` instead of plain text, and `test_log.py`'s step 7 line now ends with `812 tokens in, 46 out)`.

R7 (no new dependency) is checked by reading the diff.

Red run (2026-12-23): `test_llm_debug.py`, `test_ask.py` and `test_log.py` fail at collection (`cannot import name 'Reply' from 'askdoc.domain'`). The rest of the suite: 223 passed, 11 live tests skipped (Ollama not running).

## 3. Game plan 🔒

**Approach:** the LLM returns its text together with its two token counts. `answer()` writes them into the step 7 line and writes the raw text as one debug-level line. A `--debug` flag lowers the log level so debug lines show.

**Functions and types**
- `domain.py`: new `Reply(text: str, input_tokens: int | None, output_tokens: int | None)`, a frozen dataclass. `LLM.complete(system, prompt) -> Reply` (was `-> str`).
- `answer/ask.py`:
  - `OllamaLLM.complete` returns `Reply(content, reply.get("prompt_eval_count"), reply.get("eval_count"))`. The empty-reply error stays.
  - `answer()`: step 7 line becomes `step 7  {model} answered from {N pieces} ({s} s, {in} tokens in, {out} out)`, with `?` for a missing count. Then `log.debug("step 7  raw reply: …")` with `\n` written for each line break. `parse_reply(reply.text, …)` is unchanged.
  - `main()`: takes `--debug` and now calls `setup_log`. Until now this debug command printed no step lines at all, so it starts showing steps 5–8 too.
- `log.py`: `setup_log(quiet: bool, debug: bool = False)`. The level is WARNING when quiet, DEBUG when debug, otherwise INFO. Other callers don't change.
- `main.py`: `--debug` is removed from the arguments the same way `-q` is and passed to `setup_log`.

**Settings added to `config.py`**
- None.

**Risks and open questions**
- The raw line can contain the words "not found" (for example inside an answer's text), and then step 11 colors the whole line yellow. This is harmless, so I'm leaving it.
- Token counts are Ollama's own. Another LLM later must give its own counts, or `None`, which shows as `?`.

Approved by user: ✅ 2026-12-24

## 4. Implementation notes

- Built as planned: `Reply` in `domain.py`; `OllamaLLM.complete` reads `prompt_eval_count` and `eval_count`; `answer()` writes the counts into the step 7 line and the raw text as a debug line; `setup_log(quiet, debug=False)`; `--debug` on `askdoc.main` and `askdoc.answer.ask`.
- Case 6 correction: a broken reply makes askdoc stop with `error: LLM reply did not match the expected shape` (as since step 7), not "Not found". The raw line is logged before that error, so `--debug` shows what came back. The test now expects the error.
- Test fix: `test_log.py`'s shared `SECONDS` pattern was wrongly widened in phase 2 (steps 3 and 5 use it too); the token part now sits in its own `TOKENS` pattern used only for step 7.
- The usage line of `askdoc.answer.ask` is unchanged; `--debug` is listed in the README instead.
- Real run with `--debug`: `step 7  qwen3.5:4b answered from 4 pieces (1.5 s, 900 tokens in, 33 out)`, then the raw JSON line, then the formatted answer with Sources as before.

## 5. Result

Done 2026-12-24, on branch `refactor/step-10-structure`.

- `ASKDOC_LIVE=1 pytest`: 303 passed (284 before + 19 new), including all 21 live acceptance checks.
- `ruff check` and `ruff format --check`: clean.
- Token counts always on the step 7 line; the raw reply only with `--debug`; the formatted answer unchanged.
