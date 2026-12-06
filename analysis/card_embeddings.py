"""
Card embeddings: similarity search and deck vectors.

Uses pre-computed 768-dim ModernBERT embeddings from HuggingFace
(minimaxir/mtg-embeddings).  The parquet file must be downloaded first
via scripts/download_embeddings.py or the Settings tab button.

Core capabilities:
    - find_similar_cards(name)   → cards with similar mechanics/text
    - deck_embedding(card_list)  → single vector representing a deck
    - deck_similarity(a, b)     → cosine similarity between two decks
"""

from __future__ import annotations

import os
import numpy as np

_PARQUET_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "mtg_embeddings.parquet"
)

# All caches are keyed by file version (path, mtime_ns, size), so a re-download
# takes effect in a running process and readiness and the loaded index agree.
_loaded: tuple | None = None       # (key, {name: unit vec}, {lowercase: name})
_load_failed: tuple | None = None  # (key, reason) -- full load failed for this version
_probe: tuple | None = None        # (key, reason) -- one bounded probe per version
_COLUMNS = ["name", "embedding"]


def _vector(name, emb, dim: int | None) -> np.ndarray:
    """One row as a unit float32 vector; raises ValueError on a row _load can't use."""
    if not isinstance(name, str) or not name:
        raise ValueError(f"bad card name {name!r}")
    vec = np.array(emb, dtype=np.float32)
    if vec.ndim != 1 or vec.size == 0 or (dim and vec.size != dim) or not np.isfinite(vec).all():
        raise ValueError(f"bad embedding for {name!r}")
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def unavailable_reason() -> str | None:
    """None if the embeddings can actually be read, else why not.

    Imports pyarrow, checks the schema and decodes the first few rows of the
    columns _load() needs, once per file version. File-exists + package-found
    used to say "Ready" for a corrupt or truncated download while every
    classify call failed (#72). Never raises: an unexpected error in the check
    itself (e.g. package discovery hitting a PermissionError) is the reason."""
    try:
        return _check()
    except Exception as e:
        return f"embeddings readiness check failed ({type(e).__name__}: {e})"


def _check() -> str | None:
    global _probe
    from analysis.ml_status import missing
    path = os.path.abspath(_PARQUET_PATH)
    name = os.path.basename(path)
    try:
        st = os.stat(path)      # one stat: exists + version key, no exists/getmtime race
    except FileNotFoundError:
        return "card embeddings not downloaded (Settings > Download embeddings)"
    except OSError as e:
        return f"{name} is inaccessible ({type(e).__name__})"
    if missing("pyarrow"):
        return "pyarrow is not installed -- pip install -r requirements-ml.txt"
    key = (path, st.st_mtime_ns, st.st_size)
    if _load_failed and _load_failed[0] == key:
        return _load_failed[1]          # the probe passed but the full load didn't
    if _probe and _probe[0] == key:
        return _probe[1]
    try:
        import pyarrow.parquet as pq
    except Exception as e:
        reason = f"pyarrow failed to import ({type(e).__name__}: {e})"
    else:
        try:
            pf = pq.ParquetFile(path)
            absent = set(_COLUMNS) - set(pf.schema_arrow.names)
            if absent:
                reason = f"{name} lacks column(s) {sorted(absent)} -- re-download"
            else:
                # bounded data read: validate a few rows with _load()'s own rules
                batch = next(pf.iter_batches(batch_size=8, columns=_COLUMNS))
                dim = None
                for n, emb in zip(batch.column("name").to_pylist(),
                                  batch.column("embedding").to_pylist()):
                    dim = _vector(n, emb, dim).size
                reason = None if dim else f"{name} has no rows -- re-download"
        except Exception as e:
            reason = f"{name} is unreadable ({type(e).__name__}) -- re-download"
    _probe = (key, reason)
    return reason


def is_available() -> bool:
    """True only if the embeddings can actually be read (see unavailable_reason)."""
    return unavailable_reason() is None


def _index() -> tuple[dict[str, np.ndarray], dict[str, str]]:
    """(embeddings, lowercase->name) for the current file version, loaded once.

    Built in locals and published only when complete. A failed load is
    remembered for that version (unavailable_reason reports it, no re-read per
    deck); a replaced file is loaded fresh."""
    global _loaded, _load_failed
    path = os.path.abspath(_PARQUET_PATH)
    try:
        st = os.stat(path)
    except FileNotFoundError:
        raise FileNotFoundError(
            "Card embeddings not downloaded. "
            "Run: python -m scripts.download_embeddings"
        ) from None
    key = (path, st.st_mtime_ns, st.st_size)
    if _loaded and _loaded[0] == key:
        return _loaded[1], _loaded[2]
    if _load_failed and _load_failed[0] == key:
        raise RuntimeError(_load_failed[1])

    try:
        import pandas as pd
        df = pd.read_parquet(path, columns=_COLUMNS)
        embs: dict[str, np.ndarray] = {}
        lower: dict[str, str] = {}
        dim = None
        for name, emb in zip(df["name"], df["embedding"]):
            vec = _vector(name, emb, dim)
            dim = vec.size
            embs[name] = vec
            lower[name.lower()] = name
    except Exception as e:
        reason = (f"{os.path.basename(path)} failed to load "
                  f"({type(e).__name__}: {e}) -- re-download")
        _load_failed = (key, reason)
        raise RuntimeError(reason) from e
    _loaded = (key, embs, lower)
    return embs, lower


def _load() -> dict[str, np.ndarray]:
    """Embeddings for the current file version (see _index)."""
    return _index()[0]


def _resolve_name(name: str, index=None) -> str | None:
    """Resolve a card name (case-insensitive) to its canonical form."""
    embs, lower = index or _index()
    if name in embs:
        return name
    return lower.get(name.lower())


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def find_similar_cards(
    card_name: str,
    top_n: int = 10,
    format_filter: str | None = None,
) -> list[dict]:
    """Find cards with similar text/mechanics via cosine similarity.

    Parameters
    ----------
    card_name     : card to search for
    top_n         : number of results
    format_filter : optional format name to restrict to legal cards

    Returns
    -------
    [{"name": str, "similarity": float}] sorted by similarity desc
    """
    index = _index()
    embs = index[0]
    resolved = _resolve_name(card_name, index)
    if not resolved:
        return []

    query = embs[resolved]

    # Build matrix of all other card vectors
    names = []
    vecs = []
    for n, v in embs.items():
        if n == resolved:
            continue
        names.append(n)
        vecs.append(v)

    if not vecs:
        return []

    mat = np.stack(vecs)  # (N, 768)
    # Cosine similarity (vectors are unit-normalized)
    sims = mat @ query  # (N,)

    # Optional format filter
    legal_set = None
    if format_filter:
        try:
            from db.database import get_connection
            with get_connection() as conn:
                rows = conn.execute(
                    "SELECT card_name, legalities FROM card_data"
                ).fetchall()
            import json
            legal_set = set()
            for r in rows:
                try:
                    legs = json.loads(r["legalities"]) if r["legalities"] else {}
                    if legs.get(format_filter.lower()) == "legal":
                        legal_set.add(r["card_name"])
                except (json.JSONDecodeError, TypeError):
                    pass
        except Exception:
            legal_set = None

    # Sort and return top N
    top_indices = np.argsort(-sims)
    results = []
    for idx in top_indices:
        if len(results) >= top_n:
            break
        name = names[idx]
        if legal_set is not None and name not in legal_set:
            continue
        results.append({
            "name": name,
            "similarity": round(float(sims[idx]), 4),
        })

    return results


def deck_embedding(card_list: dict[str, int]) -> np.ndarray | None:
    """Compute a single vector representing a deck.

    Parameters
    ----------
    card_list : {card_name: quantity} dict

    Returns
    -------
    768-dim unit vector (weighted average of card embeddings), or None
    """
    index = _index()
    embs = index[0]
    vecs = []
    weights = []

    for name, qty in card_list.items():
        resolved = _resolve_name(name, index)
        if resolved and resolved in embs:
            vecs.append(embs[resolved])
            weights.append(qty)

    if not vecs:
        return None

    mat = np.stack(vecs)
    w = np.array(weights, dtype=np.float32)
    centroid = (mat.T @ w) / w.sum()

    norm = np.linalg.norm(centroid)
    if norm > 0:
        centroid /= norm

    return centroid


def deck_similarity(deck_a: dict[str, int], deck_b: dict[str, int]) -> float | None:
    """Cosine similarity between two decks (0-1 scale).

    Parameters
    ----------
    deck_a, deck_b : {card_name: quantity} dicts

    Returns
    -------
    Similarity score 0.0–1.0, or None if either deck can't be embedded.
    """
    va = deck_embedding(deck_a)
    vb = deck_embedding(deck_b)
    if va is None or vb is None:
        return None
    return float(np.dot(va, vb))


def find_closest_archetype(
    card_list: dict[str, int],
    format_name: str = "standard",
    top_n: int = 5,
) -> list[dict]:
    """Find which meta archetypes a deck is most similar to.

    Computes deck embedding for the input and compares against average
    decklists from meta standings.

    Returns
    -------
    [{"archetype": str, "similarity": float}] sorted by similarity desc
    """
    from analysis.win_rates import get_meta_standings
    from analysis.deck_analysis import get_average_deck

    user_vec = deck_embedding(card_list)
    if user_vec is None:
        return []

    standings = get_meta_standings(format_name, top=20, min_appearances=5)
    results = []

    for s in standings:
        try:
            avg = get_average_deck(s["archetype"], format_name)
            if not avg:
                continue
            # avg is a list of dicts with card_name, avg_copies
            avg_cards = {c["card_name"]: round(c["avg_copies"])
                         for c in avg if c.get("avg_copies", 0) >= 1}
            arch_vec = deck_embedding(avg_cards)
            if arch_vec is None:
                continue
            sim = float(np.dot(user_vec, arch_vec))
            results.append({
                "archetype": s["archetype"],
                "similarity": round(sim, 4),
            })
        except Exception:
            continue

    results.sort(key=lambda x: -x["similarity"])
    return results[:top_n]
