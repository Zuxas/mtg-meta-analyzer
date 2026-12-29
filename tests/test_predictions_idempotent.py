"""generate_predictions must be idempotent and canonicalized.

Regression guard for the duplicate-generation bug: before the fix, each run
for the same target_week INSERTed a fresh copy (39% of live rows were dups).
Now a re-run replaces only still-pending rows, labels are canonicalized at
insert, and intra-run canonical collisions are de-duped. Scored history
(correct IS NOT NULL) must survive a re-run untouched.
"""
import sqlite3
import pytest
from analysis import predictions as P


def test_clean_standings_drops_junk_and_merges_canonical():
    rows = [
        {"archetype": "Mono Red Aggro", "appearances": 30, "meta_share": 0.08},
        {"archetype": "Red Deck Wins", "appearances": 12, "meta_share": 0.03},  # -> Mono Red Aggro
        {"archetype": "", "appearances": 99, "meta_share": 0.5},                # junk, dropped
        {"archetype": "Izzet Prowess", "appearances": 20, "meta_share": 0.05},
    ]
    out = P._clean_standings(rows)
    names = [s["archetype"] for s in out]
    assert "" not in names and all(n.strip() for n in names)       # junk dropped
    assert names.count("Mono Red Aggro") == 1                       # merged, not split
    mra = next(s for s in out if s["archetype"] == "Mono Red Aggro")
    assert mra["appearances"] == 42                                 # 30 + 12 summed
    assert out[0]["archetype"] == "Mono Red Aggro"                  # re-sorted by plays

# 15 canned standings. Index 0 and 1 BOTH canonicalize to "Mono Red Aggro"
# ("red deck wins" is an existing alias) -> tests intra-run dedup in top_meta.
_STANDINGS = (
    [{"archetype": "Mono Red Aggro"}, {"archetype": "Red Deck Wins"}]
    + [{"archetype": f"Deck {i}"} for i in range(2, 15)]
)
for _s in _STANDINGS:
    _s.update(appearances=100, avg_points=1.0, est_match_winpct=0.5,
              top8_rate=0.2, meta_share=0.1)

_FLAT_TREND = [{"meta_share": 0.1}, {"meta_share": 0.1}]  # no trend -> trending skipped


@pytest.fixture
def seeded(tmp_path, monkeypatch):
    db = str(tmp_path / "pred.db")
    monkeypatch.setattr(P, "DB_PATH", db)
    monkeypatch.setattr(P, "_get_meta_snapshot", lambda *a, **k: [dict(s) for s in _STANDINGS])
    monkeypatch.setattr(P, "_get_trend_snapshot", lambda *a, **k: list(_FLAT_TREND))
    return db


def _rows(db):
    con = sqlite3.connect(db); con.row_factory = sqlite3.Row
    r = con.execute("SELECT format, archetype, prediction_type, target_week, correct "
                    "FROM predictions").fetchall()
    con.close()
    return r


def test_rerun_does_not_duplicate(seeded):
    P.generate_predictions(format_name="standard")
    first = _rows(seeded)
    P.generate_predictions(format_name="standard")  # same target_week again
    second = _rows(seeded)
    assert len(first) == len(second), "re-run changed the pending row count"
    keys = [(r["format"], r["archetype"], r["prediction_type"], r["target_week"]) for r in second]
    assert len(keys) == len(set(keys)), "duplicate (format,archetype,type,week) rows after re-run"


def test_labels_canonicalized(seeded):
    P.generate_predictions(format_name="standard")
    arches = {r["archetype"] for r in _rows(seeded)}
    assert "Red Deck Wins" not in arches, "raw label stored instead of canonical"
    assert "Mono Red Aggro" in arches


def test_intra_run_dedup(seeded):
    P.generate_predictions(format_name="standard")
    top = [r for r in _rows(seeded)
           if r["prediction_type"] == "top_meta" and r["archetype"] == "Mono Red Aggro"]
    assert len(top) == 1, "two raw labels collapsed to one canonical but both were logged"


def test_scored_history_survives_rerun(seeded):
    P.generate_predictions(format_name="standard")
    # mark one row scored, then regenerate the same week
    con = sqlite3.connect(seeded)
    con.execute("UPDATE predictions SET correct=1, validated_at='x' WHERE id="
                "(SELECT id FROM predictions WHERE prediction_type='top_meta' LIMIT 1)")
    con.commit(); con.close()
    scored_before = [r for r in _rows(seeded) if r["correct"] == 1]
    assert len(scored_before) == 1
    P.generate_predictions(format_name="standard")
    scored_after = [r for r in _rows(seeded) if r["correct"] == 1]
    assert len(scored_after) == 1, "a re-run deleted a scored prediction"
