# Step 11: Colored step log

File: `src/askdoc/log.py` (and the commands that print errors) · Status: Done

## 1. Requirements 🔒

Give the step lines and error lines color in the terminal, so a run is easier to read at a glance. The answer itself stays plain.

**How it works, in plain words**

A terminal reads invisible codes inside the text (ANSI codes). `\033[36m` means "switch to cyan", `\033[0m` means "back to normal". So `\033[36mstep 6\033[0m  compared with…` shows "step 6" in cyan and the rest in the normal color. Python's `logging` lets one small formatter add these codes to every step line. Nothing new to install.

Codes only make sense on a screen. Written to a file or read by a test, they show up as junk like `[36m`. So color is switched on only when the output goes straight to a terminal.

```
step 1  read sample_long.pdf: 2 pages          "step 1" cyan, rest plain
step 6  compared with 7 saved pieces: kept 2…  "step 6" cyan, rest plain
step 7  skipped: no piece to answer from        whole line yellow: nothing found or skipped
error: cannot reach Ollama …                    "error:" red, rest plain
```

**Cases to handle**
1. Normal step line in a terminal: the `step N` label is cyan, the rest plain.
2. A step line saying nothing was found or something was skipped (`step 7  skipped: …`, `step 8  not found`, `step 6  … kept 0 of …`): the whole line yellow.
3. An error line in a terminal (`error: …`) from any command: `error:` is red.
4. Output sent to a file or a pipe (`python -m askdoc.main "q" 2> log.txt`), or captured by tests: no codes at all, text exactly as today.
5. `NO_COLOR` set to any non-empty value (a common convention): no codes, even in a terminal.
6. `--quiet`: still hides the step lines; errors still show (colored in a terminal).
7. The answer and sources (stdout): never colored.

**Requirements**
1. Color is decided once per command, from stderr: on only if stderr is a terminal and `NO_COLOR` is not set.
2. The color rules (which part, which color) live in one place, `log.py`.
3. Every command's error line goes through one helper in `log.py`, so all errors look the same.
4. No new dependency; the standard library only.
5. With color off, every line is exactly what it is today, so all current tests pass unchanged.
6. The step lines' text does not change; only codes are added around parts of it.

**Decisions for you**
1. **Colors as above** (recommended): cyan step label, yellow "nothing found / skipped" lines, red `error:`. Other option: color only the step label.
2. **Errors red too** (recommended). This needs the one error helper (requirement 3) in every command's `main`. Other option: color only the step log and leave errors plain.
3. **Off switch: automatic plus `NO_COLOR`** (recommended). Other option: also add a `--no-color` flag; skipped, since `NO_COLOR=1 python -m …` already does it.

**Out of scope**
- Colors in the answer or the Sources lines.
- Colors in the Markdown reports in `output/`.
- Windows terminals that don't understand ANSI codes (macOS Terminal and iTerm do).
- A setting in `config.py` for the colors.

Approved by user: ✅ 2026-12-23, all 3 decisions as suggested (colors as above, errors red too, automatic plus NO_COLOR)

## 2. Tests

Test file: `tests/test_color.py`. A real terminal can't run inside a test, so a `StringIO` that says it is a terminal (`Tty`) stands in. It is switched on inside each test body: pytest puts its own stderr back when a test starts, so a fixture doing it would be undone.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r1_c4_color_only_on_a_terminal` | R1, C4 | ❌ | ✅ |
| `test_c5_no_color_switches_it_off` (empty `NO_COLOR` counts as not set) | C5 | ❌ | ✅ |
| `test_c1_step_label_cyan_rest_plain` | C1 | ❌ | ✅ |
| `test_c2_nothing_found_or_skipped_whole_line_yellow` (4 lines) | C2 | ❌ | ✅ |
| `test_c2_kept_10_is_not_kept_0` | C2 | ❌ | ✅ |
| `test_r6_colors_only_wrap_the_text` (8 lines: removing the codes gives the line back) | R6 | ❌ | ✅ |
| `test_c3_error_label_red_rest_plain` | C3 | ❌ | ✅ |
| `test_r1_step_lines_colored_on_a_terminal` | R1, R2 | ❌ | ✅ |
| `test_c5_no_color_on_a_terminal` | C5 | ✅ (already plain today) | ✅ |
| `test_c4_r5_captured_output_has_no_codes` | C4, R5 | ❌ | ✅ |
| `test_c3_c6_quiet_hides_steps_but_errors_still_red` | C3, C6 | ❌ | ✅ |
| `test_r3_no_command_prints_its_own_error_line` (no `print(f"error:` outside `log.py`) | R3 | ❌ | ✅ |
| `test_c3_command_error_red_on_a_terminal` (`main` with Ollama down) | C3 | ❌ | ✅ |
| `test_c7_answer_and_sources_stay_plain` | C7 | ❌ | ✅ |

R4 (no new dependency) is checked by reading the diff: `requirements.txt` does not change.

Red run (2026-12-23): 23 of 24 fail; the one that passes checks today's plain output. The rest of the suite: 245 passed, 15 live tests skipped.

## 3. Game plan 🔒

**Approach:** one formatter in `log.py` adds color codes to each step line when color is on. One function prints every error line. Each command's `main` calls that function instead of its own `print`.

**Functions** (all in `log.py`)
- `use_color(stream: TextIO | None = None, env: Mapping[str, str] | None = None) -> bool`: `stream.isatty()` and `NO_COLOR` empty or unset. Defaults are the current `sys.stderr` and `os.environ`, read at call time.
- `colorize(line: str) -> str`: a line that doesn't start with `step N` comes back unchanged. A step line containing `skipped`, `not found` or `kept 0 of` turns yellow as a whole. Any other step line gets only `step N` in cyan.
- `error_line(message: str, color: bool) -> str`: `"error: " + message`, with `error:` in red when `color` is True.
- `show_error(message: str) -> None`: prints `error_line(message, use_color())` to stderr.
- `setup_log(quiet)`: same as today, but its handler's formatter calls `colorize` when `use_color()` is True.
- Colors are the constants `CYAN`, `YELLOW`, `RED`, `RESET`, next to these functions.

**Callers:** in `add.py`, `main.py`, `answer/ask.py`, `ingest/read.py`, `ingest/chunk.py`, `store/db.py`, `store/embed.py`, `store/search.py`, `print(f"error: {x}", file=sys.stderr)` becomes `show_error(f"{x}")`. The message text stays the same.

**Settings added to `config.py`**
- None.

**Risks and open questions**
- Yellow is picked by words in the line (`skipped`, `not found`, `kept 0 of`). If a step line's wording changes later, its color may change. The tests pin the current lines.
- Usage lines (`usage: …`) stay plain: they aren't errors.

Approved by user: ✅ 2026-12-23

## 4. Implementation notes

- Built as planned in `log.py`: `use_color`, `colorize`, `error_line`, `show_error`, and a `ColorFormatter` that `setup_log` picks when color is on. About 40 lines, standard library only.
- 15 error lines in 8 files now call `show_error`; the message text is unchanged. `usage:` lines stay plain `print`s.
- Checked in a real terminal (through `script`): cyan `step N`, the yellow `step 8  not found` line, red `error:`, and the answer itself plain.

## 5. Result

Done 2026-12-23, on branch `refactor/step-10-structure`.

- `ASKDOC_LIVE=1 pytest`: 284 passed (260 before + 24 color tests), including all 21 live acceptance checks.
- `ruff check` and `ruff format --check`: clean.
- With output going to a file, a pipe or a test, or with `NO_COLOR` set, every line is exactly as before.
