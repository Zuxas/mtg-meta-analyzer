"""How the field moved across a ban."""
from analysis.tournament import share_shift


def test_delta_in_points_and_new_decks():
    now = [{"archetype": "Boros Energy", "meta_share": 0.112},
           {"archetype": "Brand New Deck", "meta_share": 0.03},
           {"archetype": "Eldrazi Tron", "meta_share": 0.091}]
    before = [{"archetype": "boros energy", "meta_share": 0.091},
              {"archetype": "Eldrazi Tron", "meta_share": 0.091},
              {"archetype": "Broodscale Combo", "meta_share": 0.051}]
    out = share_shift(now, before)
    assert out == {"boros energy": 2.1, "brand new deck": "new", "eldrazi tron": 0.0}
    assert "broodscale combo" not in out          # gone: nothing to prepare for


def test_empty_inputs():
    assert share_shift([], []) == {}
    assert share_shift(None, None) == {}


def test_gone_decks():
    from analysis.tournament import gone_decks
    now = [{"archetype": "Boros Energy"}, {"archetype": "Eldrazi Tron"}]
    before = [{"archetype": "boros energy"}, {"archetype": "Broodscale Combo"},
              {"archetype": ""}]
    assert gone_decks(now, before) == ["broodscale combo"]
    assert gone_decks(None, None) == []


def test_venue_shares_and_gap_text():
    from analysis.tournament import venue_shares, venue_gap_text
    paper = [{"archetype": "Boros Energy", "appearances": 37}, {"archetype": "Rakdos Delirium", "appearances": 19},
             {"archetype": "Other", "appearances": 324}]
    online = [{"archetype": "boros energy", "appearances": 101}, {"archetype": "Rakdos Delirium", "appearances": 9},
              {"archetype": "Other", "appearances": 784}]
    v = venue_shares(paper, online)
    assert (v["paper_lists"], v["online_lists"]) == (380, 894)
    assert round(v["paper"]["boros energy"] * 100, 1) == 9.7
    assert round(v["online"]["boros energy"] * 100, 1) == 11.3
    assert venue_gap_text("Boros Energy", v) == ""              # 1.6 points apart
    assert venue_gap_text("Rakdos Delirium", v) == "paper 5.0"  # 5.0 vs 1.0
    assert venue_gap_text("Nobody Plays This", v) == ""
    assert venue_gap_text("Boros Energy", {}) == ""
    assert venue_shares([], None) == {"paper": {}, "online": {}, "paper_lists": 0, "online_lists": 0}


def test_week_move_text():
    from analysis.tournament import week_move_text
    w = {"shift": {"eldrazi tron": 6.7, "boros energy": -3.1, "ruby storm": -1.2, "new deck": "new"},
         "share": {"eldrazi tron": 0.158, "boros energy": 0.082, "ruby storm": 0.025, "new deck": 0.02},
         "lists": 196, "days": 7}
    assert week_move_text("Eldrazi Tron", w) == "rising: 15.8 last 7 days"
    assert week_move_text("Boros Energy", w) == "falling: 8.2 last 7 days"
    assert week_move_text("Ruby Storm", w) == ""            # under three points
    assert week_move_text("New Deck", w) == ""              # no since-ban share to compare
    assert week_move_text("Nobody", w) == "" and week_move_text("Eldrazi Tron", {}) == ""


def test_paper_first_rules_and_field_line():
    from analysis.tournament import lead_with_paper, pooled_share, field_line
    v = {"paper": {"boros energy": 0.092, "domain zoo": 0.046}, "online": {"boros energy": 0.121, "domain zoo": 0.017},
         "paper_lists": 391, "online_lists": 848, "date": "2026-11-30"}
    assert lead_with_paper(None, v) and not lead_with_paper("online", v) and not lead_with_paper("paper", v)
    assert not lead_with_paper(None, dict(v, paper_lists=120)) and not lead_with_paper(None, {})
    assert round(pooled_share("Boros Energy", v) * 100, 1) == 11.2
    assert round(pooled_share("Domain Zoo", v) * 100, 1) == 2.6
    assert field_line(None, v).startswith("Field: PAPER events since the 2026-11-30 ban, 391 lists")
    assert "1,239 lists" in field_line(None, v)
    assert field_line("online", v).startswith("Field: online events only, 848 lists")
    assert field_line("paper", v).startswith("Field: paper events only, 391 lists")
    assert "too few to lead with" in field_line(None, dict(v, paper_lists=120))
    assert field_line(None, {}) == ""


def test_sample_shape():
    from analysis.tournament import sample_shape, sample_shape_text, field_line
    s = sample_shape([(4, 4), (8, 8), (16, 16), (4, 4), (32, 32), (0, 0)])
    assert (s["events"], s["lists"], s["median"], s["deepest"]) == (5, 64, 8, 8)
    assert abs(s["top3_share"] - 56 / 64) < 1e-9
    short, long = sample_shape_text(s)
    assert short == "5 events, median 8 lists each"
    assert "the three largest events are 88% of the lists" in long and "top finishers" in long
    assert sample_shape([]) == {} and sample_shape_text({}) == ("", "")
    v = {"paper": {}, "online": {}, "paper_lists": 391, "online_lists": 848, "date": "2026-11-30"}
    assert "Sample: 5 events, median 8 lists each" in field_line(None, v, short)
    assert "Sample:" not in field_line("online", v, short)


def test_event_spread_counts_events_not_lists():
    from analysis.tournament import event_spread, spread_text
    sp = event_spread([(1, "Boros Energy"), (1, "Boros Energy"), (1, "boros energy "), (2, "Boros Energy"),
                       (2, "Eldrazi Tron"), (3, "Eldrazi Tron"), (4, None)])
    assert sp == {"events": 4, "by_deck": {"boros energy": 2, "eldrazi tron": 2}}
    assert spread_text("Boros Energy", sp) == "In 2 of 4 paper events since the ban."
    assert spread_text("Living End", sp) == "" and spread_text("X", {}) == ""
    assert event_spread([]) == {"events": 0, "by_deck": {}}


def test_pairings_total_counts_each_pairing_once():
    from analysis.tournament import pairings_total
    t = {"A": {"B": {"wins": 3, "losses": 2}, "A": {"wins": 1, "losses": 1}},
         "B": {"A": {"wins": 2, "losses": 3}, "C": {"wins": 4, "losses": 0, "total": 5}}}
    assert pairings_total(t) == 5 + 2 + 5 and pairings_total({}) == 0 and pairings_total(None) == 0


def test_venue_shares_refuse_the_matches_fallback(monkeypatch):
    """A thin side comes back as match seats from the matches table: no venue split then."""
    import analysis.win_rates as wr_
    from analysis.tournament import ban_venue_shares, from_matches
    real = [{"archetype": "A", "appearances": 60}, {"archetype": "B", "appearances": 40}]
    seats = [{"archetype": "A", "appearances": 464, "_source": "matches"}]
    assert from_matches(seats) and not from_matches(real) and not from_matches(None)
    monkeypatch.setattr(wr_, "get_meta_standings",
                        lambda fmt, event_type=None, **kw: seats if event_type == "paper" else real)
    assert ban_venue_shares("pioneer") == {}
    monkeypatch.setattr(wr_, "get_meta_standings", lambda fmt, event_type=None, **kw: real)
    assert ban_venue_shares("pioneer")["paper_lists"] == 100
