"""Step 3 tests: askdoc/store/embed.py.
Case and requirement ids (C1, R3, ...) refer to steps/03-embed.md.

Tests marked "real model" load BAAI/bge-m3. The first run downloads it (about 2.3 GB)
and caches it; later runs load it from the cache. The other tests use a fake model.
Step 10: the model is an object passed in (`SentenceEmbedder`), not a module-level cache.
"""

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from conftest import FakeEmbedder

from askdoc import config
from askdoc.ingest.chunk import Piece, chunk_pages
from askdoc.ingest.read import read_pdf
from askdoc.store import embed
from askdoc.store.embed import SentenceEmbedder, embed_pieces

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "samples" / "sample_clean.pdf"


def piece(text: str, number: int = 1, heading: str = "Fees") -> Piece:
    return Piece("note.pdf", 1, number, heading, text)


def lengths(texts: list[str]) -> np.ndarray:
    """Row i is [len(texts[i])], so a test can tell which vector belongs to which text."""
    return np.array([[float(len(text))] for text in texts], dtype=np.float32)


@pytest.fixture
def fake() -> FakeEmbedder:
    return FakeEmbedder(lengths)


@pytest.fixture(scope="module")
def clean_pieces() -> list[Piece]:
    return chunk_pages(read_pdf(CLEAN))


@pytest.fixture(scope="module")
def clean_vectors(clean_pieces: list[Piece], real_embedder: SentenceEmbedder) -> np.ndarray:
    """Real model."""
    return embed_pieces(clean_pieces, real_embedder)


# --- settings ------------------------------------------------------------------------------


def test_r1_model_name_in_config_and_shared_with_tokenizer() -> None:
    assert config.EMBED_MODEL == "BAAI/bge-m3"
    assert config.TOKENIZER_NAME == config.EMBED_MODEL


def test_r5_bge_m3_needs_no_prefixes() -> None:
    assert config.EMBED_PASSAGE_PREFIX == ""
    assert config.EMBED_QUERY_PREFIX == ""


# --- fake model ----------------------------------------------------------------------------


def test_r4_all_pieces_in_one_batched_call(fake: FakeEmbedder) -> None:
    pieces = [piece("One.", 1), piece("Two two.", 2), piece("Three three three.", 3)]
    embed_pieces(pieces, fake)
    assert fake.calls == [[p.embed_text for p in pieces]]


def test_r5_passage_prefix_goes_before_embed_text(
    fake: FakeEmbedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "EMBED_PASSAGE_PREFIX", "passage: ")
    pieces = [piece("Seat rent is 3,500 taka.")]
    embed_pieces(pieces, fake)
    assert fake.calls == [["passage: note.pdf › Fees: Seat rent is 3,500 taka."]]


def test_r6_vector_n_belongs_to_piece_n(fake: FakeEmbedder) -> None:
    pieces = [piece("Short.", 1), piece("A much longer sentence here.", 2), piece("Mid one.", 3)]
    before = list(pieces)
    vectors = embed_pieces(pieces, fake)
    assert vectors[:, 0].tolist() == [float(len(p.embed_text)) for p in pieces]
    assert pieces == before


def test_c5_piece_over_model_limit_fails_loudly() -> None:
    fake = FakeEmbedder(lengths, limit=18)  # 20 tokens minus the start and end tokens
    long_text = "This piece has far more than twenty tokens in it, so the end would be lost."
    pieces = [piece("Short."), piece(long_text, 2)]
    with pytest.raises(ValueError, match="piece 2"):
        embed_pieces(pieces, fake)
    assert fake.calls == []


def test_c6_no_pieces_no_model_call() -> None:
    class NoModel(FakeEmbedder):
        def max_tokens(self) -> int:
            raise AssertionError("model loaded for zero pieces")

        def embed(self, texts: list[str]) -> np.ndarray:
            raise AssertionError("model loaded for zero pieces")

    assert len(embed_pieces([], NoModel())) == 0


def test_c4_model_load_failure_short_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(*args: object, **kwargs: object) -> None:
        raise OSError("connection refused")

    monkeypatch.setattr(embed, "SentenceTransformer", broken)
    assert embed.main([str(CLEAN)]) == 1
    err = capsys.readouterr().err
    assert err.startswith(f"error: cannot load model {config.EMBED_MODEL}")
    assert "Traceback" not in err


# --- real model ----------------------------------------------------------------------------


def test_r2_vectors_have_length_one(clean_vectors: np.ndarray) -> None:
    assert np.allclose(np.linalg.norm(clean_vectors, axis=1), 1.0, atol=1e-5)


def test_r3_c1_one_1024_vector_per_mixed_piece(
    clean_pieces: list[Piece], clean_vectors: np.ndarray
) -> None:
    """sample_clean pieces mix Bengali and English."""
    assert clean_vectors.shape == (len(clean_pieces), 1024)
    assert clean_vectors.dtype == np.float32
    assert np.isfinite(clean_vectors).all()


def test_c2_translation_scores_higher_than_unrelated_text(real_embedder: SentenceEmbedder) -> None:
    bn, en, en_other = real_embedder.embed(
        [
            "বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা।",
            "The scholarship amount is 5,000 taka per month.",
            "The library opens at 9 am on weekdays.",
        ]
    )
    assert bn @ en > bn @ en_other

    en, bn, bn_other = real_embedder.embed(
        [
            "Applicants must be full-time students.",
            "আবেদনকারীদের অবশ্যই পূর্ণকালীন শিক্ষার্থী হতে হবে।",
            "হোস্টেলে প্রবেশের শেষ সময় রাত ১০টা।",
        ]
    )
    assert en @ bn > en @ bn_other


def test_c8_same_input_same_vectors(
    clean_pieces: list[Piece], clean_vectors: np.ndarray, real_embedder: SentenceEmbedder
) -> None:
    assert np.allclose(embed_pieces(clean_pieces, real_embedder), clean_vectors, atol=1e-6)


# --- command (real model, runs after the tests above have cached it) ---------------------


def run(args: list[str], cwd: Path, offline: bool = False) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "HF_HUB_OFFLINE": "1"} if offline else None
    return subprocess.run(
        [sys.executable, "-m", "askdoc.store.embed", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
    )


def test_r7_r8_command_writes_report_offline(tmp_path: Path) -> None:
    result = run([str(CLEAN)], tmp_path, offline=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "sample_clean.pdf: 3 pieces embedded with BAAI/bge-m3, 1024 numbers each",
        "report: output/sample_clean.embeddings.md",
    ]
    report = (tmp_path / "output" / "sample_clean.embeddings.md").read_text(encoding="utf-8")
    for text in ["Eligibility", "Payment", "Renewal", "1024", "1.000", "## Similarity"]:
        assert text in report


def test_r7_command_errors(tmp_path: Path) -> None:
    usage = run([], tmp_path)
    assert usage.returncode == 2
    assert "usage: python -m askdoc.store.embed <file.pdf>" in usage.stderr

    missing = run(["missing.pdf"], tmp_path)
    assert missing.returncode == 1
    assert missing.stderr.startswith("error: missing.pdf")
    assert not (tmp_path / "output").exists()
