"""Settings for askdoc, in one place."""

# Embedding model, used for pieces (step 3) and questions (step 5). Changing it means
# re-embedding everything. BGE-M3 needs no prefixes; multilingual-E5 needs
# "passage: " and "query: ".
EMBED_MODEL = "BAAI/bge-m3"
EMBED_PASSAGE_PREFIX = ""
EMBED_QUERY_PREFIX = ""
EMBED_BATCH_SIZE = 16

# Token counting uses the embedding model's own tokenizer, so counts match what it reads.
TOKENIZER_NAME = EMBED_MODEL

# Piece size, counted on the text that gets embedded, file and heading prefix included.
CHUNK_MAX_TOKENS = 300
CHUNK_OVERLAP_SENTENCES = 1

# Longest question accepted, same tokenizer. Longer questions are refused, not cut.
QUESTION_MAX_TOKENS = 300

# Search: how many pieces to return, and the lowest score a piece needs to be kept.
# Retuned on the 11 test questions in step 9.
SEARCH_TOP_K = 5
SEARCH_THRESHOLD = 0.40

# LLM that writes the answer (step 7): a local model served by Ollama.
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3.5:4b"
LLM_TIMEOUT_SECONDS = 120  # the first call also loads the model into memory

# Answer output (step 8): characters of piece text quoted per source.
QUOTE_CHARS = 120

# Local database of saved pieces and vectors, relative to the folder you run from. Gitignored.
DB_PATH = "data/askdoc.db"

# Report files from the commands, relative to the folder you run them from. Gitignored.
OUTPUT_DIR = "output"
