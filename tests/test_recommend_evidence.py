"""Best Deck must not invent a ranking when most matchups have no results."""
import analysis.deck_recommender as R
import analysis.win_rates as W


def _standings():
    return [{"archetype": a, "appearances": n, "meta_share": n / 100, "est_match_winpct": 0.5}
            for a, n in (("A", 50), ("B", 30), ("C", 20))]


def _patch(monkeypatch, real):
    monkeypatch.setattr(W, "get_meta_standings", lambda *a, **k: _standings())
    monkeypatch.setattr(W, "get_real_matchup_winrates", lambda *a, **k: real)
    monkeypatch.setattr(R, "_get_trends", lambda *a, **k: {})
    import analysis.tournament as T
    monkeypatch.setattr(T, "newest_ban", lambda f: None)


def test_insufficient_evidence_rule():
    assert R.insufficient_evidence(0, 3) and R.insufficient_evidence(1, 3)
    assert not R.insufficient_evidence(2, 3) and not R.insufficient_evidence(0, 0)


def test_no_results_lists_the_field_without_scores(monkeypatch):
    _patch(monkeypatch, {})
    r = R.recommend_deck("modern", top=3, weeks=4)
    assert r["insufficient"] is True
    assert [x["archetype"] for x in r["recommendations"]] == ["A", "B", "C"]      # by share
    assert all(x["score"] is None for x in r["recommendations"])
    assert "Not enough evidence" in r["meta_snapshot"] and "0 of 3" in r["meta_snapshot"]


def test_enough_results_still_ranks(monkeypatch):
    real = {"A": {"B": {"win_rate": 0.4}, "C": {"win_rate": 0.4}}, "B": {"C": {"win_rate": 0.5}}}
    _patch(monkeypatch, real)
    r = R.recommend_deck("modern", top=3, weeks=4)
    assert not r.get("insufficient")
    assert r["recommendations"][-1]["archetype"] == "A" and r["recommendations"][0]["score"] is not None
