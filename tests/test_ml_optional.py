"""#72: an optional ML feature either works or reports itself unavailable.
It never raises, with or without pyarrow / gensim / scikit-learn installed."""
import pytest

from analysis import ml_status


@pytest.fixture
def nothing_installed(monkeypatch):
    monkeypatch.setattr(ml_status, "missing", lambda module: True)


def test_status_names_what_is_missing(nothing_installed):
    st = ml_status.ml_status()
    assert st["knn_classifier"] == "unavailable: pyarrow is not installed"
    assert st["card2vec"] == "unavailable: gensim is not installed"
    line = ml_status.summary()
    assert line.startswith("ML features OFF") and "requirements-ml.txt" in line


def test_summary_when_everything_is_installed(monkeypatch):
    monkeypatch.setattr(ml_status, "missing", lambda module: False)
    assert ml_status.summary() == "ML features: all available"


def test_embeddings_are_not_available_without_pyarrow(nothing_installed, tmp_path, monkeypatch):
    from analysis import card_embeddings
    f = tmp_path / "emb.parquet"
    f.write_bytes(b"x")                       # the file exists...
    monkeypatch.setattr(card_embeddings, "_PARQUET_PATH", str(f))
    assert card_embeddings.is_available() is False   # ...but it cannot be read


def test_classifiers_return_nothing_instead_of_raising(nothing_installed, tmp_path, monkeypatch):
    from analysis import card_embeddings, cooccurrence_embeddings, knn_classifier
    f = tmp_path / "emb.parquet"
    f.write_bytes(b"x")
    monkeypatch.setattr(card_embeddings, "_PARQUET_PATH", str(f))
    assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    (tmp_path / "knn_modern.pkl").write_bytes(b"not a pickle")
    monkeypatch.setattr(knn_classifier, "_MODEL_DIR", tmp_path)
    assert knn_classifier.load_knn("modern") is None
    (tmp_path / "card2vec_modern.model").write_bytes(b"x")
    monkeypatch.setattr(cooccurrence_embeddings, "_MODEL_DIR", tmp_path)
    assert cooccurrence_embeddings.load_card2vec("modern") is None
    assert cooccurrence_embeddings.find_functional_substitutes("Lightning Bolt", "modern") == []


def test_real_environment_never_raises():
    for state in ml_status.ml_status().values():
        assert state == "ok" or state.startswith("unavailable: ")
