"""Integrity: get_real_matchup_winrates defaults to OBSERVED pairings.

Inferred `bracket_finals` rows are real finals but a selection-biased,
championship-only slice. They must not feed the general-field matchup estimator
by default, nor let a bracket-only archetype qualify under the appearance
threshold. `sources="inferred"` / `"combined"` opt into the other views.
"""
import sqlite3
import pytest


@pytest.fixture
def mixed_sources(tmp_path, monkeypatch):
    import db.database as dbm
    monkeypatch.setattr(dbm, "DB_PATH", str(tmp_path / "a.db"))
    monkeypatch.setattr(dbm, "ARCHIVE_PATH", str(tmp_path / "a_arch.db"))
    dbm.init_db()
    from db.matches_queries import _ensure_table
    _ensure_table()
    from analysis import win_rates as wr
    wr._query_cache.clear()

    con = sqlite3.connect(dbm.DB_PATH)

    row = {"k": 0}

    def ins(p1a, p2a, result, source, n):
        for _ in range(n):
            row["k"] += 1
            k = row["k"]
            con.execute(
                "INSERT INTO matches (event_id, round, player1, player2,"
                " player1_arch, player2_arch, result, format, event_date, source)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("e", k, f"p{k}", f"q{k}", p1a, p2a, result, "Standard",
                 "2026-10-01", source))

    # Observed: Deck A beats Deck B 7-3 (10 games) from real Melee pairings.
    ins("Deck A", "Deck B", "player1", "mtgmelee", 7)
    ins("Deck A", "Deck B", "player2", "mtgmelee", 3)
    # Inferred finals for the SAME pair: 4 games, all A wins.
    ins("Deck A", "Deck B", "player1", "bracket_finals", 4)
    # A pair that exists ONLY in inferred finals.
    ins("Deck C", "Deck D", "player1", "bracket_finals", 2)
    con.commit()
    con.close()
    return wr


def _get(wr, **kw):
    return wr.get_real_matchup_winrates("standard", min_matches=1,
                                        min_arch_appearances=1, **kw)


def test_observed_is_the_default_and_excludes_bracket(mixed_sources):
    wr = mixed_sources
    default = _get(wr)
    observed = _get(wr, sources="observed")
    assert default == observed                      # observed is the default
    cell = default["Deck A"]["Deck B"]
    assert cell["total"] == 10 and cell["wins"] == 7   # only the observed games
    # The bracket-only pair must not appear anywhere (matchup OR eligibility).
    assert "Deck C" not in default
    assert all("Deck C" not in opp and "Deck D" not in opp
               for opp in default.values())


def test_inferred_only_view(mixed_sources):
    wr = mixed_sources
    inf = _get(wr, sources="inferred")
    assert inf["Deck A"]["Deck B"]["total"] == 4    # only bracket finals
    assert inf["Deck C"]["Deck D"]["total"] == 2    # bracket-only pair present


def test_combined_pools_both_sources(mixed_sources):
    wr = mixed_sources
    comb = _get(wr, sources="combined")
    assert comb["Deck A"]["Deck B"]["total"] == 14  # 10 observed + 4 inferred
    assert comb["Deck C"]["Deck D"]["total"] == 2


def test_cache_key_separates_sources(mixed_sources):
    wr = mixed_sources
    obs = _get(wr, sources="observed")["Deck A"]["Deck B"]["total"]
    comb = _get(wr, sources="combined")["Deck A"]["Deck B"]["total"]
    assert obs == 10 and comb == 14                 # no cross-source cache bleed
