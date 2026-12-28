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
    assert line.startswith("ML dependencies MISSING") and "requirements-ml.txt" in line


def test_summary_when_everything_is_installed(monkeypatch):
    monkeypatch.setattr(ml_status, "missing", lambda module: False)
    assert ml_status.summary() == "ML dependencies: all installed"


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


def test_unavailable_classifier_warns_once_not_per_deck(nothing_installed, tmp_path, monkeypatch, capsys):
    from analysis import card_embeddings, knn_classifier
    (tmp_path / "emb.parquet").write_bytes(b"x")
    monkeypatch.setattr(card_embeddings, "_PARQUET_PATH", str(tmp_path / "emb.parquet"))
    monkeypatch.setattr(knn_classifier, "_warned", set())
    for _ in range(3):
        assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    out = capsys.readouterr().out
    assert out.count("[ml] KNN classifier unavailable: pyarrow is not installed") == 1


def test_classifier_error_is_reported_once_not_raised(tmp_path, monkeypatch, capsys):
    from analysis import card_embeddings, knn_classifier
    monkeypatch.setattr(card_embeddings, "unavailable_reason", lambda: None)
    monkeypatch.setattr(knn_classifier, "_warned", set())

    def boom(fmt):
        raise RuntimeError("corrupt model")
    monkeypatch.setattr(knn_classifier, "load_knn", boom)
    assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    assert capsys.readouterr().out.count("RuntimeError: corrupt model") == 1


class _StaleModel:
    """Unpickling warns exactly like a scikit-learn estimator from another version."""
    trained_with = "1.0.0"

    def __init__(self):
        self.k = 5

    def __setstate__(self, state):
        import warnings
        import sklearn
        from sklearn.exceptions import InconsistentVersionWarning
        self.__dict__.update(state)
        warnings.warn(InconsistentVersionWarning(
            estimator_name="KNeighborsClassifier",
            current_sklearn_version=sklearn.__version__,
            original_sklearn_version=_StaleModel.trained_with))


@pytest.mark.parametrize("trained_with, loads", [("0.24.2", False), ("1.0.0", True)])
def test_load_knn_checks_the_pickled_sklearn_version(trained_with, loads, tmp_path, monkeypatch, capsys):
    pytest.importorskip("sklearn")
    import pickle
    from analysis import knn_classifier
    monkeypatch.setattr(knn_classifier, "_MODEL_DIR", tmp_path)
    monkeypatch.setattr(knn_classifier, "_warned", set())
    monkeypatch.setattr(_StaleModel, "trained_with", trained_with)
    (tmp_path / "knn_modern.pkl").write_bytes(pickle.dumps(_StaleModel()))
    assert (knn_classifier.load_knn("modern") is not None) is loads
    out = capsys.readouterr().out
    assert f"scikit-learn {trained_with}" in out
    # a model that loads and predicts is not "unavailable"
    assert ("unavailable" in out) is (not loads) and ("compatible" in out) is loads


class _VersionedModel:
    """Unpickles with its own pickled version; warns only when it differs.
    `hooks[version]` runs inside __setstate__, i.e. inside load_knn's capture window."""
    hooks: dict = {}

    def __init__(self, trained_with):
        self.trained_with = trained_with

    def __setstate__(self, state):
        import warnings
        import sklearn
        from sklearn.exceptions import InconsistentVersionWarning
        self.__dict__.update(state)
        hook = _VersionedModel.hooks.get(self.trained_with)
        if hook:
            hook()
        if self.trained_with != sklearn.__version__:
            warnings.warn(InconsistentVersionWarning(
                estimator_name="KNeighborsClassifier",
                current_sklearn_version=sklearn.__version__,
                original_sklearn_version=self.trained_with))


def test_concurrent_loads_keep_their_own_version_warnings(tmp_path, monkeypatch, capsys):
    """Round-5 repro: Modern (0.x pickle) starts loading, Standard (current
    pickle) enters its capture window, Modern warns and exits. Unserialized,
    the warning lands in Standard's list: Modern returns the incompatible
    model and Standard returns None. The events force that interleaving; with
    the lock the waits just time out and the loads run one after the other."""
    sklearn = pytest.importorskip("sklearn")
    import pickle
    import threading
    from analysis import knn_classifier
    monkeypatch.setattr(knn_classifier, "_MODEL_DIR", tmp_path)
    monkeypatch.setattr(knn_classifier, "_warned", set())
    (tmp_path / "knn_standard.pkl").write_bytes(pickle.dumps(_VersionedModel(sklearn.__version__)))
    (tmp_path / "knn_modern.pkl").write_bytes(pickle.dumps(_VersionedModel("0.24.2")))

    results = {}
    standard_inside, modern_done = threading.Event(), threading.Event()
    standard = threading.Thread(
        target=lambda: results.update(standard=knn_classifier.load_knn("standard")))

    def modern_hook():                      # inside Modern's window, before its warning
        standard.start()
        standard_inside.wait(timeout=1.0)

    def standard_hook():                    # inside Standard's window
        standard_inside.set()
        modern_done.wait(timeout=5.0)

    monkeypatch.setattr(_VersionedModel, "hooks",
                        {"0.24.2": modern_hook, sklearn.__version__: standard_hook})
    results["modern"] = knn_classifier.load_knn("modern")
    modern_done.set()
    standard.join(timeout=10)
    assert not standard.is_alive()
    assert results["modern"] is None
    assert isinstance(results["standard"], _VersionedModel)
    out = capsys.readouterr().out
    assert "knn_modern.pkl was trained with scikit-learn 0.24.2" in out
    assert "knn_standard.pkl" not in out


def test_untrained_format_warns_once_per_format(tmp_path, monkeypatch, capsys):
    from analysis import card_embeddings, knn_classifier
    monkeypatch.setattr(card_embeddings, "unavailable_reason", lambda: None)
    monkeypatch.setattr(knn_classifier, "_MODEL_DIR", tmp_path)       # no models
    monkeypatch.setattr(knn_classifier, "_warned", set())
    for fmt in ("modern", "modern", "modern", "standard"):
        assert knn_classifier.classify_deck({"Lightning Bolt": 4}, fmt) is None
    out = capsys.readouterr().out
    assert out.count("no trained model for modern -- Settings > Train KNN") == 1
    assert out.count("no trained model for standard") == 1


def _fake_pyarrow(monkeypatch, names=("name", "embedding"), schema_error=None,
                  batch_error=None, calls=None, rows=(("Lightning Bolt", [0.1] * 4),)):
    """Stand-in pyarrow.parquet.ParquetFile so these run with or without pyarrow."""
    import sys, types
    cols = {"name": [r[0] for r in rows], "embedding": [r[1] for r in rows]}

    class ParquetFile:
        def __init__(self, path):
            if calls is not None:
                calls.append(path)
            if schema_error:
                raise schema_error
            self.schema_arrow = types.SimpleNamespace(names=list(names))

        def iter_batches(self, batch_size, columns):
            if batch_error:
                raise batch_error
            yield types.SimpleNamespace(column=lambda c: types.SimpleNamespace(
                to_pylist=lambda: list(cols[c])))

    pa, pq = types.ModuleType("pyarrow"), types.ModuleType("pyarrow.parquet")
    pq.ParquetFile = ParquetFile
    pa.parquet = pq
    monkeypatch.setitem(sys.modules, "pyarrow", pa)
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", pq)


@pytest.fixture
def emb_file(tmp_path, monkeypatch):
    from analysis import card_embeddings
    f = tmp_path / "emb.parquet"
    f.write_bytes(b"truncated download")
    monkeypatch.setattr(card_embeddings, "_PARQUET_PATH", str(f))
    monkeypatch.setattr(card_embeddings, "_probe", None)
    monkeypatch.setattr(card_embeddings, "_loaded", None)
    monkeypatch.setattr(card_embeddings, "_load_failed", None)
    monkeypatch.setattr(ml_status, "missing", lambda module: False)   # pyarrow "found"
    return f


def test_unreadable_parquet_is_not_ready_and_knn_says_why(emb_file, monkeypatch, capsys):
    from analysis import card_embeddings, knn_classifier
    calls = []
    _fake_pyarrow(monkeypatch, schema_error=OSError("Parquet magic bytes not found"), calls=calls)
    monkeypatch.setattr(knn_classifier, "_warned", set())
    assert card_embeddings.is_available() is False
    assert "emb.parquet is unreadable (OSError)" in card_embeddings.unavailable_reason()
    assert len(calls) == 1                                  # probed once, then cached
    assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    assert "KNN classifier unavailable: emb.parquet is unreadable" in capsys.readouterr().out


def test_broken_pyarrow_import_is_not_ready(emb_file, monkeypatch):
    import sys
    from analysis import card_embeddings
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)   # import raises ImportError
    assert card_embeddings.unavailable_reason().startswith("pyarrow failed to import")


def test_readable_parquet_with_the_right_columns_is_ready(emb_file, monkeypatch):
    from analysis import card_embeddings
    _fake_pyarrow(monkeypatch)
    assert card_embeddings.is_available() is True
    _fake_pyarrow(monkeypatch, names=["name"])
    monkeypatch.setattr(card_embeddings, "_probe", None)
    assert "lacks column(s) ['embedding']" in card_embeddings.unavailable_reason()


def test_readable_schema_but_undecodable_data_is_not_ready(emb_file, monkeypatch):
    from analysis import card_embeddings
    _fake_pyarrow(monkeypatch, batch_error=OSError("corrupt data page"))
    assert card_embeddings.is_available() is False
    assert "emb.parquet is unreadable (OSError)" in card_embeddings.unavailable_reason()


def test_replaced_file_is_probed_again(emb_file, monkeypatch):
    from analysis import card_embeddings
    calls = []
    _fake_pyarrow(monkeypatch, batch_error=OSError("corrupt data page"), calls=calls)
    assert card_embeddings.is_available() is False
    _fake_pyarrow(monkeypatch, calls=calls)                 # the re-download is good
    assert card_embeddings.is_available() is False          # same file version -> cached
    emb_file.write_bytes(b"a fresh, longer download")
    assert card_embeddings.is_available() is True
    assert len(calls) == 2


@pytest.mark.parametrize("error, expect", [
    (FileNotFoundError, "not downloaded"),       # deleted between checks: the old race
    (PermissionError, "emb.parquet is inaccessible (PermissionError)"),
])
def test_stat_failure_is_a_reason_not_a_crash(error, expect, emb_file, monkeypatch, capsys):
    import os
    from analysis import card_embeddings, knn_classifier
    real_stat, target = os.stat, os.path.abspath(str(emb_file))

    def stat(path, *a, **kw):
        if os.path.abspath(str(path)) == target:
            raise error(target)
        return real_stat(path, *a, **kw)
    monkeypatch.setattr(card_embeddings.os, "stat", stat)
    monkeypatch.setattr(knn_classifier, "_warned", set())
    assert expect in card_embeddings.unavailable_reason()
    assert card_embeddings.is_available() is False
    for _ in range(3):
        assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    assert capsys.readouterr().out.count(f"KNN classifier unavailable: ") == 1


@pytest.mark.parametrize("bad_row", [
    (None, [0.1] * 4),                      # null name: _load() calls name.lower()
    ("Shock", [0.1] * 3),                   # dimension differs from row 0
    ("Shock", [float("nan")] * 4),          # unusable vector
])
def test_probe_rejects_a_sampled_row_the_loader_cannot_use(bad_row, emb_file, monkeypatch):
    from analysis import card_embeddings
    _fake_pyarrow(monkeypatch, rows=(("Lightning Bolt", [0.1] * 4), bad_row))
    assert card_embeddings.is_available() is False
    assert "unreadable (ValueError)" in card_embeddings.unavailable_reason()


def test_failed_full_load_then_replacement(emb_file, monkeypatch, capsys):
    """Probe passes, a bad row beyond its batch breaks the full load: nothing is
    published, readiness turns False, no re-read per deck; a replaced file loads."""
    import pandas as pd
    from analysis import card_embeddings, knn_classifier
    _fake_pyarrow(monkeypatch)                                  # first batch is fine
    good = [("Lightning Bolt", [1.0, 0, 0, 0]), ("Shock", [0.9, 0.1, 0, 0])]
    table = {"rows": good + [(None, [0.1] * 4)]}                # bad row past the probe
    reads = []

    def read_parquet(path, columns):
        reads.append(path)
        return pd.DataFrame(table["rows"], columns=columns)
    monkeypatch.setattr(pd, "read_parquet", read_parquet)

    class Clf:
        def predict(self, vec):
            return ["Burn"]

        def predict_proba(self, vec):
            return __import__("numpy").array([[1.0]])
    monkeypatch.setattr(knn_classifier, "load_knn", lambda fmt: Clf())
    monkeypatch.setattr(knn_classifier, "_warned", set())

    assert card_embeddings.is_available() is True
    for _ in range(2):
        assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    assert len(reads) == 1                                      # failure cached per version
    assert card_embeddings._loaded is None                      # no partial index published
    assert card_embeddings.is_available() is False              # readiness agrees
    assert "failed to load (ValueError" in card_embeddings.unavailable_reason()
    assert capsys.readouterr().out.count("KNN classifier unavailable:") == 1

    table["rows"] = good                                        # re-download
    emb_file.write_bytes(b"a fresh, longer, valid download")
    assert card_embeddings.is_available() is True
    assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") == ("Burn", 1.0)
    assert len(reads) == 2
    assert card_embeddings.deck_embedding({"lightning bolt": 1}) is not None


def test_dependency_discovery_failure_is_a_reason_not_a_crash(emb_file, monkeypatch, capsys):
    from analysis import card_embeddings, knn_classifier
    calls = []

    def missing(module):
        calls.append(module)
        raise PermissionError("site-packages denied")
    monkeypatch.setattr(ml_status, "missing", missing)
    monkeypatch.setattr(knn_classifier, "_warned", set())
    assert "readiness check failed (PermissionError" in card_embeddings.unavailable_reason()
    assert card_embeddings.is_available() is False
    calls.clear()
    for _ in range(3):
        assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    assert len(calls) == 3                                  # one discovery per call, not two
    out = capsys.readouterr().out
    assert out.count("KNN classifier unavailable: ") == 1
    assert "readiness check failed (PermissionError" in out


def test_classifier_handler_survives_a_raising_readiness_check(monkeypatch, capsys):
    from analysis import card_embeddings, knn_classifier
    monkeypatch.setattr(knn_classifier, "_warned", set())

    def boom():
        raise RuntimeError("probe exploded")
    monkeypatch.setattr(card_embeddings, "unavailable_reason", boom)
    for _ in range(2):
        assert knn_classifier.classify_deck({"Lightning Bolt": 4}, "modern") is None
    out = capsys.readouterr().out
    assert out.count("KNN classifier unavailable: RuntimeError: probe exploded") == 1
