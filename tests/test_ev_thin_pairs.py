"""EV vs Field: a pair with 5-9 matches is on file and shown, but does not move the total."""
import analysis.deck_ev as E


def _run(monkeypatch, table, shares):
    import analysis.win_rates as wr
    import db.saved_decks as sd
    import db.untapped_queries as uq
    monkeypatch.setattr(sd, "get_deck", lambda _id: {"name": "d", "archetype": "Rock", "format": "modern"})
    monkeypatch.setattr(sd, "get_sb_plans", lambda _id: [])
    monkeypatch.setattr(uq, "get_untapped_matchup_matrix", lambda fmt: {})
    monkeypatch.setattr(wr, "get_real_matchup_winrates", lambda fmt, min_matches=10: {
        a: {b: s for b, s in row.items() if s["total"] >= min_matches} for a, row in table.items()})
    monkeypatch.setattr(E, "_ban_note", lambda *a, **k: "")
    monkeypatch.setattr(E, "_game_one_prior", lambda *a, **k: {})
    monkeypatch.setattr(E, "field_label", lambda name, fmt: name)
    return E.compute_deck_ev(1, field_shares=shares)


def test_thin_pair_is_shown_and_counted_as_fifty(monkeypatch):
    table = {"Rock": {"Paper": {"win_rate": 2 / 7, "total": 7}, "Scissors": {"win_rate": 0.60, "total": 200}}}
    r = _run(monkeypatch, table, {"Paper": 0.5, "Scissors": 0.5, "Lizard": 0.0})
    by = {x["opponent"]: x for x in r["rows"]}
    assert by["Paper"]["source"] == "thin" and by["Paper"]["sample_n"] == 7
    assert round(by["Paper"]["thin_wr"], 3) == 0.286 and by["Paper"]["pre_board_wr"] == 0.5
    assert by["Scissors"]["source"] == "paper" and by["Lizard"]["source"] == "guess"
    assert round(r["field_weighted_wr"], 3) == 0.55            # 2-7 did not pull it to 0.443
    assert round(r["guess_share"], 2) == 0.5 and round(r["observed_share"], 2) == 0.5


def test_ten_matches_enter_the_total(monkeypatch):
    table = {"Rock": {"Paper": {"win_rate": 0.3, "total": 10}}}
    r = _run(monkeypatch, table, {"Paper": 1.0})
    assert r["rows"][0]["source"] == "paper" and round(r["field_weighted_wr"], 2) == 0.30
    assert E.EV_MIN_MATCHES == 10


def test_range_treats_a_thin_pair_as_unknown():
    from gui.tabs.prep_checklist import ev_range
    row = {"share": 0.5, "pre_board_wr": 0.5, "sample_n": 0, "source": "guess"}
    paper = {"share": 0.5, "pre_board_wr": 0.6, "sample_n": 200, "source": "paper"}
    as_guess = ev_range({"rows": [paper, row]})
    as_thin = ev_range({"rows": [paper, {**row, "sample_n": 7, "source": "thin"}]})
    assert as_thin == as_guess
