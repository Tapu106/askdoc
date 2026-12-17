# Step 3: Embed pieces

File: `src/askdoc/store/embed.py` · Status: Done ✅

## 1. Requirements 🔒

Turn each piece into a vector: a fixed-length list of numbers that stands for its meaning. Pieces with close meaning get close vectors, across English and Bengali. The model reads `piece.embed_text` (`file › heading: text`), not the bare text.

**Example.** Three short texts, one vector each (numbers made up, real ones are 1024 long):

```
"বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।"            → [0.021, -0.044, 0.013, ...]
"The scholarship is 5,000 taka per month."   → [0.019, -0.040, 0.017, ...]   close to the first
"The library opens at 9 am."                 → [-0.035, 0.008, 0.051, ...]  far from both
```

Closeness = cosine similarity, a score from -1 to 1. With vectors of length 1 it is a plain dot product.

**Cases to handle**
1. Bengali, English and mixed pieces: all embedded by one multilingual model.
2. Cross-language meaning: a Bengali sentence and its English translation score higher than two unrelated sentences.
3. First run: the model downloads once (hundreds of MB to 2 GB) with progress shown, then loads from the local cache.
4. Download fails (no internet, disk full): short error, exit 1, no traceback.
5. Piece longer than the model's input limit: the model would cut the end off silently. Chunking keeps pieces at 300 tokens or less; embed checks it and fails loudly if not.
6. No pieces (every page skipped): empty result, no model call.
7. No GPU: runs on CPU. A 2-3 page PDF has about 5-15 pieces, so seconds.
8. Same input twice: same vectors (equal to 6 decimal places).

**Requirements**
1. Model name lives in one place, `config.py`. The chunk tokenizer uses the same name, so the token count always matches the model.
2. Each vector is normalized to length 1.
3. Every vector has the model's size (1024 for BGE-M3, 384 for e5-small).
4. Pieces are embedded in batches, not one call per piece.
5. Prefix rules ("passage: " / "query: " for E5, none for BGE-M3) live in one place, so step 5 embeds questions the same way.
6. Output keeps order: vector N belongs to piece N. Pieces themselves are not changed.
7. A command `python -m askdoc.store.embed <file.pdf>` runs read → chunk → embed, prints a 2-line summary and writes `output/<name>.embeddings.md`. The report shows, per piece: page, heading, vector size, length (should be 1.000), first 5 numbers, and a similarity table of every piece against every other piece.
8. Works offline after the first download.

**Decisions for you**
1. **Model.**

   | Model | Download | Vector | Input limit | Prefixes | Bengali |
   |---|---:|---:|---:|---|---|
   | **BAAI/bge-m3** (recommended) | 2.3 GB | 1024 | 8192 | none | strongest |
   | intfloat/multilingual-e5-base | 1.1 GB | 768 | 512 | needed | good |
   | intfloat/multilingual-e5-small | 0.5 GB | 384 | 512 | needed | weaker |

   BGE-M3: best Bengali, no prefix rules to get wrong, and the chunk tokenizer is already BGE-M3. Cost: 2.3 GB download once, and each question run loads it (a few seconds). All three share one tokenizer, so switching later means only a config change and a re-embed.
2. **Library: sentence-transformers** (recommended). Standard, one call does batching and normalizing, works for all three models. Adds PyTorch (about 300 MB installed). The other option, fastembed (ONNX), is lighter but supports fewer models.
3. **Report includes a similarity table** (recommended). Lets you see by eye that same-topic pieces score high, before step 6 search exists.

**Out of scope**
- Saving vectors (step 4) and embedding questions (step 5). Step 3 only defines the prefix rule step 5 will reuse.
- GPU support, model quantization, comparing models on test questions (step 9 can, if search fails).
- Fixing the Bengali letter loss from step 1. Damaged words embed as damaged words.

Approved by user: ✅ 2026-12-17, all 3 decisions as suggested (BGE-M3, sentence-transformers, similarity table)

## 2. Tests

Test file: `tests/test_embed.py`

Tests marked *real* load BGE-M3. The others use a fake model, so they are fast and need no download.

| Test | Checks requirement or case | Result before code | Result after code |
|------|----------------------------|:---:|:---:|
| `test_r1_model_name_in_config_and_shared_with_tokenizer` | R1 | ❌ | ✅ |
| `test_r5_bge_m3_needs_no_prefixes` | R5 | ❌ | ✅ |
| `test_r4_all_pieces_in_one_batched_call` | R4 | ❌ | ✅ |
| `test_r5_passage_prefix_goes_before_embed_text` | R5 | ❌ | ✅ |
| `test_r6_vector_n_belongs_to_piece_n` | R6 | ❌ | ✅ |
| `test_c5_piece_over_model_limit_fails_loudly` | C5 | ❌ | ✅ |
| `test_c6_no_pieces_no_model_call` | C6 | ❌ | ✅ |
| `test_c4_model_load_failure_short_error` | C4 | ❌ | ✅ |
| `test_r2_vectors_have_length_one` (real) | R2 | ❌ | ✅ |
| `test_r3_c1_one_1024_vector_per_mixed_piece` (real) | R3, C1, C7 | ❌ | ✅ |
| `test_c2_translation_scores_higher_than_unrelated_text` (real) | C2 | ❌ | ✅ |
| `test_c8_same_input_same_vectors` (real) | C8 | ❌ | ✅ |
| `test_r7_r8_command_writes_report_offline` (real) | R7, R8 | ❌ | ✅ |
| `test_r7_command_errors` | R7 | ❌ | ✅ |

C3 (download progress shown) is checked by eye on the first run.

Red run (2026-12-17), against throwaway stubs that were deleted right after: 14 of 14 fail.

## 3. Game plan 🔒

**Approach:** read → chunk → embed. Load the model once per run and keep it. Put the passage prefix in front of each piece's `embed_text`, check every piece fits the model's input limit, then hand all texts to the model in one call. The library batches them and normalizes each vector to length 1. The command prints a 2-line summary and writes a Markdown report with the same helpers as step 2a.

**Files**
- `src/askdoc/store/__init__.py`: docstring only.
- `src/askdoc/store/embed.py`: everything below.
- `requirements.txt`: add `sentence-transformers>=3` (brings PyTorch and transformers).

**Functions**
- `load_model() -> SentenceTransformer`: cached, loads `config.EMBED_MODEL` on CPU. The first call downloads it with a progress bar.
- `embed_texts(texts: list[str]) -> np.ndarray`: one `model.encode(..., batch_size=config.EMBED_BATCH_SIZE, normalize_embeddings=True)` call. Returns float32, shape (n, 1024). Step 5 reuses it with the query prefix.
- `embed_pieces(pieces: list[Piece]) -> np.ndarray`: empty list → empty array, no model. Otherwise builds `EMBED_PASSAGE_PREFIX + piece.embed_text` and checks each with `count_tokens` against the model limit (`max_seq_length` minus 2 for the start and end tokens the model adds). Over the limit → `ValueError("piece N has T tokens, over the model limit of L")`. Then `embed_texts`.
- `main(argv) -> int`: usage → exit 2. `ReadError` → `error: ...`, exit 1. Model load failure → `error: cannot load model BAAI/bge-m3: ...`, exit 1. Otherwise prints `sample_clean.pdf: 3 pieces embedded with BAAI/bge-m3, 1024 numbers each` and `report: output/sample_clean.embeddings.md`.
- `embeddings_report(pieces, vectors) -> str`:
  - Title and summary.
  - Table `| Piece | Page | Heading | Size | Length | First 5 numbers |`. Length shows as `1.000`.
  - `## Similarity`: a piece × piece table of scores (`vectors @ vectors.T`, 2 decimals), with one line on how to read it (1.00 = same text, higher = closer meaning).

**Settings added to `config.py`**
- `EMBED_MODEL = "BAAI/bge-m3"`
- `TOKENIZER_NAME = EMBED_MODEL` (was its own string; now it cannot drift from the model)
- `EMBED_PASSAGE_PREFIX = ""` and `EMBED_QUERY_PREFIX = ""` (E5 would need `"passage: "` / `"query: "`)
- `EMBED_BATCH_SIZE = 16`

**Risks and open questions**
- First `pytest` run downloads 2.3 GB and PyTorch install adds a few hundred MB. Later runs load the model from cache, which adds roughly 10-20 s to the test suite (model loaded in-process once and once by the command test).
- BGE-M3 ships only `pytorch_model.bin`, which newer transformers load only with a recent PyTorch. The current PyTorch (2.15) is fine.
- CPU is forced over Apple's MPS GPU, for steady numbers; a 2-3 page PDF is fast enough on CPU.
- C2 (cross-language) is a real check of the model. If it fails, that is a finding about the model, not a bug to code around.
- `ruff` flags the test imports as unsorted until `askdoc.store` exists; it clears once the package is created.

Approved by user: ✅ 2026-12-17

## 4. Implementation notes

- Built as planned: `src/askdoc/store/embed.py`, `store/__init__.py`, config settings, `sentence-transformers>=3` in `requirements.txt` (installed 6.3.0 with PyTorch 2.15.0, transformers 5.27.1).
- Test fix: `test_c5` gave the fake model a limit of 10 tokens. With the 2 start/end tokens the plan reserves, only 8 are left, and the short piece `note.pdf › Fees: Short.` is 9 tokens, so piece 1 was flagged instead of piece 2. Raised the fake limit to 20. The code was not changed.
- The model cache is 4.3 GB, not 2.3 GB: transformers fetched a `model.safetensors` copy next to the `pytorch_model.bin` the repo ships. Both sit in `~/.cache/huggingface/hub/models--BAAI--bge-m3`.
- Cross-language scores (test C2): Bengali vs its English translation 0.80, vs unrelated English 0.49. English vs its Bengali translation 0.92, vs unrelated Bengali 0.42.

## 5. Result

- `pytest`: 67 passed (14 new), about 30 s with the model cached
- `ruff check`: clean, `ruff format`: clean
- Checked by eye, offline (`HF_HUB_OFFLINE=1`):
  - `sample_clean`: 3 pieces, `sample_long`: 4, `sample_problems`: 2 (skipped page not embedded). Every vector 1024 numbers, length 1.000.
  - `sample_long` similarity: the three Hostel Rules pieces score 0.67-0.72 with each other, the Library piece 0.54-0.65 with them.
  - `sample_locked.pdf`: `error: sample_locked.pdf: password protected, not supported`, exit 1.
