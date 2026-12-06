"""Which optional machine-learning features can actually run (#72).

pyarrow, gensim and scikit-learn are optional (requirements-ml.txt). When one
is missing the features used to fail on every call while every caller
swallowed the error, so nothing reported it. This is the one place that says.

    python -m analysis.ml_status
"""
from __future__ import annotations

import importlib.util

# feature -> (module it needs, what it does)
FEATURES = {
    "knn_classifier": ("pyarrow", "KNN archetype classifier (card embeddings are a parquet file)"),
    "knn_models":     ("sklearn", "loading the trained KNN models"),
    "card2vec":       ("gensim", "Card2Vec functional substitutes"),
}


def missing(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is None
    except (ImportError, ValueError):
        return True


def ml_status() -> dict[str, str]:
    """{feature: "ok" | "unavailable: <module> is not installed"}."""
    return {name: (f"unavailable: {mod} is not installed" if missing(mod) else "ok")
            for name, (mod, _) in FEATURES.items()}


def summary() -> str:
    """One line for a log header. Packages only -- whether the embeddings file
    and trained models load is card_embeddings.unavailable_reason / load_knn."""
    off = [f"{n} ({s.split(': ', 1)[1]})" for n, s in ml_status().items() if s != "ok"]
    if not off:
        return "ML dependencies: all installed"
    return ("ML dependencies MISSING, features OFF: " + "; ".join(off)
            + " -- pip install -r requirements-ml.txt")


if __name__ == "__main__":
    for name, state in ml_status().items():
        print(f"{name:16} {state:45} {FEATURES[name][1]}")
