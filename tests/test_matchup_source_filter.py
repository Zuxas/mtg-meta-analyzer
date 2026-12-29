"""Integrity: real-WR estimators default to OBSERVED pairings.

Inferred `bracket_finals` rows (and legacy `bracket_sf`/`bracket_qf`) are real
finals but a selection-biased, partly-fabricated slice. They must not feed the
general-field matchup estimator OR the archetype tally / mirror counts / RCQ
fallbacks by default, nor let a bracket-only archetype clear the appearance
threshold. `sources="inferred"/"combined"` are raw opt-in research modes; an
unknown selector must raise.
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
    # A legacy inferred source (bracket_sf) -- must be caught by LIKE 'bracket%'.
    ins("Deck E", "Deck F", "player1", "bracket_sf", 2)
    con.commit()
    con.close()
    return wr


def _mu(wr, maa=1, **kw):
    return wr.get_real_matchup_winrates("standard", min_matches=1,
                                        min_arch_appearances=maa, **kw)


# --------------------------------------------------------------------------
# Matchup estimator
# --------------------------------------------------------------------------

def test_observed_is_the_default_and_excludes_every_bracket_source(mixed_sources):
    wr = mixed_sources
    default = _mu(wr)
    assert default == _mu(wr, sources="observed")       # observed is the default
    cell = default["Deck A"]["Deck B"]
    assert cell["total"] == 10 and cell["wins"] == 7    # only the observed games
    # No bracket-only pair appears, incl. the legacy bracket_sf one.
    for only_inferred in ("Deck C", "Deck D", "Deck E", "Deck F"):
        assert only_inferred not in default
        assert all(only_inferred not in opp for opp in default.values())


def test_eligibility_filter_is_source_scoped(mixed_sources):
    """The appearance-eligibility query must filter by source too, not just the
    matchup WHERE clause. Deck A has 10 observed seats but 14 combined; at a
    threshold of 11, A/B survives ONLY under a mode that counts its inferred
    seats -- so observed must drop it and combined must keep it."""
    wr = mixed_sources
    observed = _mu(wr, maa=11)
    combined = _mu(wr, maa=11, sources="combined")
    assert "Deck A" not in observed                     # 10 observed seats < 11
    assert combined["Deck A"]["Deck B"]["total"] == 14  # 10 + 4 inferred, kept


def test_inferred_only_includes_legacy_bracket_sources(mixed_sources):
    wr = mixed_sources
    inf = _mu(wr, sources="inferred")
    assert inf["Deck A"]["Deck B"]["total"] == 4        # only bracket finals
    assert inf["Deck C"]["Deck D"]["total"] == 2        # bracket-only pair
    assert inf["Deck E"]["Deck F"]["total"] == 2        # legacy bracket_sf, caught


def test_combined_pools_both_sources(mixed_sources):
    wr = mixed_sources
    comb = _mu(wr, sources="combined")
    assert comb["Deck A"]["Deck B"]["total"] == 14      # 10 observed + 4 inferred
    assert comb["Deck C"]["Deck D"]["total"] == 2


def test_unknown_selector_raises_before_cache(mixed_sources):
    wr = mixed_sources
    with pytest.raises(ValueError):
        wr.get_real_matchup_winrates("standard", sources="infered")  # typo
    with pytest.raises(ValueError):
        wr.get_real_archetype_winrates("standard", sources="bogus")


# --------------------------------------------------------------------------
# Archetype tally / mirror counts (the RCQ-equity leak path, F1)
# --------------------------------------------------------------------------

def test_archetype_tally_respects_observed_by_default(mixed_sources):
    wr = mixed_sources
    observed = wr.get_real_archetype_winrates("standard", min_matches=1)
    # A bracket-only archetype must not surface in the general-field tally...
    for only_inferred in ("Deck C", "Deck D", "Deck E", "Deck F"):
        assert only_inferred not in observed
    # Deck A's observed tally excludes its 4 inferred games.
    assert observed["Deck A"]["total"] == 10
    # ...but the combined mode does include them.
    combined = wr.get_real_archetype_winrates("standard", min_matches=1,
                                              sources="combined")
    assert combined["Deck A"]["total"] == 14
    assert "Deck C" in combined
