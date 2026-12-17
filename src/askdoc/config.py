"""Settings for askdoc, in one place."""

# Same tokenizer as the embedding model. BGE-M3 and multilingual-E5 share it (XLM-RoBERTa).
TOKENIZER_NAME = "BAAI/bge-m3"

# Piece size, counted on the text that gets embedded, file and heading prefix included.
CHUNK_MAX_TOKENS = 300
CHUNK_OVERLAP_SENTENCES = 1

# Report files from the commands, relative to the folder you run them from. Gitignored.
OUTPUT_DIR = "output"
