"""Step 10 tests: code structure.
Case and requirement ids (C5, R3, ...) refer to steps/10-structure.md.
Most tests read the source files; none loads a model.
"""

import ast
from pathlib import Path

import pytest
from conftest import FakeEmbedder

from askdoc import domain

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "askdoc"
FILES = sorted(SRC.rglob("*.py"))
STAGES = {"ingest": 0, "store": 1, "answer": 2}  # pipeline order


def name(path: Path) -> str:
    return path.relative_to(SRC).as_posix()


def askdoc_imports(path: Path) -> set[str]:
    """Every askdoc module a file imports, anywhere ('from askdoc import x' counts as askdoc.x)."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module == "askdoc":
            found |= {f"askdoc.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("askdoc."):
            found.add(node.module or "")
        elif isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names if alias.name.startswith("askdoc")}
    return found


def files_containing(text: str) -> list[str]:
    return [name(path) for path in FILES if text in path.read_text(encoding="utf-8")]


# --- R2: one home for shared types and rules ------------------------------------------------


def test_r2_domain_holds_what_every_stage_shares() -> None:
    for attr in [
        "Page", "Piece", "Result", "Answer", "NOT_FOUND", "AskdocError", "ModelMismatchError",
        "Embedder", "LLM", "is_bengali", "normalize", "check_model",
    ]:  # fmt: skip
        assert hasattr(domain, attr), attr
    assert domain.NOT_FOUND == "Not found in the document"


def test_r2_shared_types_defined_once() -> None:
    for type_name in ("Page", "Piece", "Result", "Answer"):
        defined = [
            name(path)
            for path in FILES
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
            if isinstance(node, ast.ClassDef) and node.name == type_name
        ]
        assert defined == ["domain.py"], type_name


@pytest.mark.parametrize(
    "rule",
    [
        "Not found in the document",  # the not-found reply
        "\\u0980",  # the Bengali block, written as an escape
        'normalize("NFC"',  # text cleanup
        "re-embed everything",  # the model-mismatch message (R7)
    ],
)
def test_r2_r7_shared_rule_written_once(rule: str) -> None:
    assert files_containing(rule) == ["domain.py"]


def test_r2_is_bengali_and_normalize() -> None:
    assert domain.is_bengali("ক") and domain.is_bengali("৫")
    assert not domain.is_bengali("a") and not domain.is_bengali("5")
    assert domain.normalize("\u0995\u09c7\u09be\u09a8") == "\u0995\u09cb\u09a8"  # কোন, NFC


# --- R3, R4: layers point one way ------------------------------------------------------------


def test_r3_db_only_stores() -> None:
    from askdoc.store import db

    assert askdoc_imports(SRC / "store" / "db.py") <= {
        "askdoc.config", "askdoc.domain", "askdoc.log",
    }  # fmt: skip
    assert not hasattr(db, "add_file")


def test_r3_add_connects_steps_1_to_4() -> None:
    from askdoc.add import add_file

    assert callable(add_file)


@pytest.mark.parametrize(
    "path", [p for p in FILES if p.parent.name in STAGES], ids=lambda p: name(p)
)
def test_r4_no_stage_imports_a_later_stage(path: Path) -> None:
    own = STAGES[path.parent.name]
    for module in askdoc_imports(path):
        parts = module.split(".")
        assert parts[1] not in ("add", "main"), f"{name(path)} imports {module}"
        if parts[1] in STAGES:
            assert STAGES[parts[1]] <= own, f"{name(path)} imports later stage {module}"


# --- R5: interfaces for the parts that change ------------------------------------------------


def test_r5_real_parts_match_the_interfaces() -> None:
    from askdoc.answer.ask import OllamaLLM
    from askdoc.store.embed import SentenceEmbedder

    assert isinstance(SentenceEmbedder(), domain.Embedder)
    assert isinstance(OllamaLLM(), domain.LLM)


def test_r5_c5_fakes_match_the_interfaces_too() -> None:
    assert isinstance(FakeEmbedder(), domain.Embedder)


def test_r5_no_module_level_model_cache() -> None:
    from askdoc.store import embed

    assert not hasattr(embed, "load_model")


def test_r5_creating_the_embedder_loads_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    from askdoc.store import embed

    def no_load(*args: object, **kwargs: object) -> None:
        raise AssertionError("model loaded too early")

    monkeypatch.setattr(embed, "SentenceTransformer", no_load)
    embedder = embed.SentenceEmbedder()
    assert embedder.name == "BAAI/bge-m3"
    assert embedder.loaded is False


# --- R6: one base error ----------------------------------------------------------------------


def test_r6_every_askdoc_error_shares_one_base() -> None:
    from askdoc.answer.ask import AskError
    from askdoc.ingest.read import ReadError
    from askdoc.store.db import DbError
    from askdoc.store.search import SearchError

    for error in (ReadError, DbError, SearchError, AskError, domain.ModelMismatchError):
        assert issubclass(error, domain.AskdocError), error.__name__


# --- R7: model check written once ------------------------------------------------------------


def test_r7_model_check() -> None:
    domain.check_model(None, "BAAI/bge-m3")  # nothing saved yet
    domain.check_model("BAAI/bge-m3", "BAAI/bge-m3")
    with pytest.raises(
        domain.ModelMismatchError,
        match="database was built with e5, not BAAI/bge-m3; "
        "re-embed everything or switch the model back",
    ):
        domain.check_model("e5", "BAAI/bge-m3")


# --- R8: docs --------------------------------------------------------------------------------


def test_r8_docs_show_the_new_add_command_and_layout() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "python -m askdoc.add" in readme
    assert "askdoc.store.db add" not in readme
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert "domain.py" in claude and "add.py" in claude
