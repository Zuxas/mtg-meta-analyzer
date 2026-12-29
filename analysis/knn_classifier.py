"""
KNN Archetype Classifier — deck embedding → archetype prediction.

Uses card embeddings (Phase 4 text-based or Phase 5 co-occurrence) to
represent each deck as a vector, then classifies unknown decks via
K-Nearest Neighbors against known tournament decklists.

This serves as Layer 4 in the archetype normalization pipeline —
a fallback when name-based matching and signature cards fail.
"""

from __future__ import annotations

import os
import pickle
import threading
from pathlib import Path

import numpy as np

_MODEL_DIR = Path(__file__).parent.parent / "data" / "models"


def _ensure_model_dir():
    _MODEL_DIR.mkdir(parents=True, exist_ok=True)


def build_training_set(
    format_name: str,
    min_decks_per_arch: int = 5,
) -> tuple[np.ndarray, list[str], list[str]] | None:
    """Build training data from known decklists.

    Returns (X, y, card_names_order) or None if insufficient data.
    X: (n_decks, embedding_dim) array
    y: archetype labels
    """
    from analysis.card_embeddings import is_available, deck_embedding
    if not is_available():
        return None

    from db.database import get_connection
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT d.id AS deck_id, d.archetype, c.name AS card_name, dc.quantity
            FROM decks d
            JOIN deck_cards dc ON dc.deck_id = d.id
            JOIN cards c ON c.id = dc.card_id
            JOIN events e ON e.id = d.event_id
            WHERE lower(e.format) = lower(?)
              AND d.archetype IS NOT NULL AND d.archetype != ''
              AND dc.is_sideboard = 0
            ORDER BY d.id
        """, [format_name]).fetchall()
    finally:
        conn.close()

    if not rows:
        return None

    # Group into decklists
    from collections import defaultdict
    deck_cards: dict[int, dict[str, int]] = defaultdict(dict)
    deck_archs: dict[int, str] = {}
    # Train on canonical labels and skip placeholder ones: raw labels split one
    # deck across spellings ("Izzet Phoenix" / "Arclight Phoenix"), which makes
    # neighbours disagree. Measured 2026-12-29 on Standard: the April model
    # (raw labels, 8 months stale) agreed with 32% of current labels at 5/5
    # confidence; a fresh canonical-label model scored 96.6% held-out at 5/5
    # (docs/reports/2026-12-29-knn-empty-archetype-recovery.md).
    from analysis.archetypes import canonical_label, is_junk
    canon: dict[str, str | None] = {}
    for r in rows:
        raw = r["archetype"]
        if raw not in canon:
            canon[raw] = None if is_junk(raw) else canonical_label(raw)
        if canon[raw] is None:
            continue
        deck_cards[r["deck_id"]][r["card_name"]] = r["quantity"]
        deck_archs[r["deck_id"]] = canon[raw]

    # Count archetypes, filter to those with enough samples
    arch_counts: dict[str, int] = defaultdict(int)
    for arch in deck_archs.values():
        arch_counts[arch] += 1
    valid_archs = {a for a, c in arch_counts.items() if c >= min_decks_per_arch}

    X_list = []
    y_list = []
    for deck_id, cards in deck_cards.items():
        arch = deck_archs[deck_id]
        if arch not in valid_archs:
            continue
        vec = deck_embedding(cards)
        if vec is not None:
            X_list.append(vec)
            y_list.append(arch)

    if len(X_list) < 10:
        return None

    return np.stack(X_list), y_list, list(valid_archs)


def train_knn(
    format_name: str,
    n_neighbors: int = 5,
) -> "sklearn.neighbors.KNeighborsClassifier | None":
    """Train and save a KNN classifier for the given format.

    Returns the trained classifier, or None if insufficient data.
    """
    from sklearn.neighbors import KNeighborsClassifier

    result = build_training_set(format_name)
    if result is None:
        return None

    X, y, _ = result
    print(f"Training KNN on {len(X)} decklists, {len(set(y))} archetypes...")

    clf = KNeighborsClassifier(n_neighbors=n_neighbors, metric="cosine")
    clf.fit(X, y)

    _ensure_model_dir()
    path = _MODEL_DIR / f"knn_{format_name}.pkl"
    with open(path, "wb") as f:
        pickle.dump(clf, f)
    print(f"Model saved to {path}")

    return clf


_warned: set[str] = set()
_LOAD_LOCK = threading.Lock()


def _say_once(msg: str) -> None:
    """One line per process, not one per deck. Callers (the scrapers' Layer 4,
    the Untapped opponent classifier) swallow everything, so without this a
    dead classifier was silent (#72)."""
    if msg not in _warned:
        _warned.add(msg)
        print(f"[ml] {msg}")


def _warn_once(reason: str) -> None:
    _say_once(f"KNN classifier unavailable: {reason}")


def load_knn(format_name: str) -> "sklearn.neighbors.KNeighborsClassifier | None":
    """Load a previously trained KNN model.

    scikit-learn records its version inside every pickle and warns
    (InconsistentVersionWarning) when it differs from the running one. A
    major-version mismatch is refused; a minor one loads with a retrain hint."""
    path = _MODEL_DIR / f"knn_{format_name}.pkl"
    if not path.exists():
        _warn_once(f"no trained model for {format_name} -- Settings > Train KNN")
        return None
    from analysis.ml_status import missing
    if missing("sklearn"):          # the pickle is a scikit-learn object (#72)
        _warn_once("scikit-learn is not installed -- pip install -r requirements-ml.txt")
        return None
    import warnings
    from sklearn.exceptions import InconsistentVersionWarning
    # catch_warnings swaps process-global state, so two overlapping loads
    # (GUI + worker thread) would read each other's version warnings and
    # could pass a 0.x pickle through the gate.
    # ponytail: serializes KNN loads only; warnings from unrelated threads in
    # this window can still land in `caught`, but only our pickle's
    # InconsistentVersionWarning is acted on.
    with _LOAD_LOCK, warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", InconsistentVersionWarning)
        with open(path, "rb") as f:
            clf = pickle.load(f)
    for w in caught:
        if isinstance(w.message, InconsistentVersionWarning):
            old, new = w.message.original_sklearn_version, w.message.current_sklearn_version
            if old.split(".")[0] != new.split(".")[0]:
                _warn_once(f"{path.name} was trained with scikit-learn {old}, running {new} "
                           "-- retrain (Settings > Train KNN)")
                return None
            _say_once(f"KNN model {path.name} trained with scikit-learn {old}, running {new}; "
                      "loaded (compatible), retrain when convenient")
            break
    return clf


def classify_deck(
    card_list: dict[str, int],
    format_name: str,
) -> tuple[str, float] | None:
    """Classify a deck's archetype using KNN.

    Parameters
    ----------
    card_list    : {card_name: quantity}
    format_name  : format for model selection

    Returns
    -------
    (predicted_archetype, confidence) or None if no model / can't embed.
    Confidence is the proportion of k neighbors that agree.
    """
    from analysis.card_embeddings import deck_embedding, unavailable_reason
    try:
        reason = unavailable_reason()
        if reason:
            _warn_once(reason)
            return None

        clf = load_knn(format_name)
        if clf is None:
            return None

        vec = deck_embedding(card_list)
        if vec is None:
            return None

        vec = vec.reshape(1, -1)

        # Get prediction and confidence via predict_proba
        prediction = str(clf.predict(vec)[0])
        proba = clf.predict_proba(vec)[0]
        confidence = float(proba.max())
    except Exception as e:      # say it once instead of every caller's `except: pass`
        # a failed embeddings load is now recorded by the readiness probe: use its
        # wording so the next call's early return doesn't print a second line
        try:
            reason = unavailable_reason()   # never raises; guarded so this handler can't either
        except Exception:
            reason = None
        _warn_once(reason or f"{type(e).__name__}: {e}")
        return None

    return prediction, round(confidence, 3)


def hybrid_classify(
    card_list: dict[str, int],
    format_name: str,
    min_confidence: float = 0.6,
) -> str | None:
    """Archetype name for a pasted list, or None if no confident match.

    Since 2026-12-29: card-overlap vote first (`analysis.card_knn`), signature
    rules as the fallback. The embedding KNN that used to be the fallback is no
    longer consulted -- it was about half wrong on decks without a near-copy.
    `min_confidence` is kept for callers and unused.
    """
    try:
        from analysis.card_knn import classify_cards
        hit = classify_cards(card_list, format_name)
        if hit:
            return hit[0]
    except Exception as e:
        _warn_once(f"card_knn: {type(e).__name__}: {e}")
    try:
        from analysis.archetype_classifier import classify_by_cards
        return classify_by_cards(card_list, format_name) or None
    except Exception:
        return None


# 5/5 neighbours agreeing. Held-out Standard accuracy by threshold (2026-12-29,
# 42k decks): >=0.6 -> 89.8%, >=0.8 -> 93.2%, >=0.9 -> 96.6% at 75% coverage.
#
# DO NOT TRUST THAT NUMBER FOR UNLABELED DECKS. Held-out decks have near-copies
# in the training set; decks the source left unlabeled mostly do not, and the
# training labels themselves are partly wrong. A spot check of 14 unanimous
# votes on unlabeled Standard decks found about half wrong (an Azorius Oculus
# list voted "Izzet Cauldron"). So `backfill_junk_labels(commit=True)` has not
# been run on the live DB and nothing in the app calls it. Re-validate after
# source labels are restored (scripts/backfill_source_labels.py) and add a
# nearest-neighbour distance gate before using it for real.
BACKFILL_MIN_CONFIDENCE = 0.9


def backfill_junk_labels(
    format_name: str | None = None,
    min_confidence: float = BACKFILL_MIN_CONFIDENCE,
    commit: bool = False,
    progress=None,
) -> list[tuple[int, str, str, float]]:
    """Label decks whose archetype is empty/placeholder from their mainboard.

    Returns [(deck_id, format, predicted_label, confidence)] for every deck at
    or above ``min_confidence``. Writes only when ``commit`` is true, and only
    through ``set_label_if_junk`` -- a curated label is never replaced.
    """
    from db.database import get_connection, register_label_functions, set_label_if_junk

    with get_connection() as conn:
        register_label_functions(conn)
        rows = conn.execute(
            """
            SELECT d.id, lower(e.format) AS fmt,
                   GROUP_CONCAT(c.name || ':' || dc.quantity, '|') AS cards
            FROM decks d
            JOIN events e ON e.id = d.event_id
            JOIN deck_cards dc ON dc.deck_id = d.id AND dc.is_sideboard = 0
            JOIN cards c ON c.id = dc.card_id
            WHERE is_junk(d.archetype) AND (? IS NULL OR lower(e.format) = lower(?))
            GROUP BY d.id
            """,
            (format_name, format_name),
        ).fetchall()

    out: list[tuple[int, str, str, float]] = []
    for n, row in enumerate(rows, 1):
        card_list: dict[str, int] = {}
        for entry in row["cards"].split("|"):
            name, _, qty = entry.rpartition(":")
            if name and qty.isdigit():
                card_list[name] = int(qty)
        result = classify_deck(card_list, row["fmt"]) if card_list else None
        if result and result[1] >= min_confidence:
            out.append((row["id"], row["fmt"], result[0], result[1]))
            if commit:
                set_label_if_junk(row["id"], result[0])
        if progress and n % 250 == 0:
            progress(f"Checked {n}/{len(rows)} unlabeled decks, {len(out)} classified.")
    return out


if __name__ == "__main__":
    # python -m analysis.knn_classifier [format] [--commit] [--retrain]
    import sys
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    fmt = args[0] if args else None
    if "--retrain" in sys.argv:
        for f in ([fmt] if fmt else ["standard", "pioneer", "modern", "legacy", "pauper"]):
            train_knn(f)
    found = backfill_junk_labels(fmt, commit="--commit" in sys.argv, progress=print)
    from collections import Counter
    for (f, label), n in Counter((f, l) for _, f, l, _ in found).most_common(25):
        print(f"{n:5d}  {f:9s} {label}")
    print(f"{len(found)} decks {'labeled' if '--commit' in sys.argv else 'would be labeled (dry run; add --commit)'}")
