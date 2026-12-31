"""The RC prep summary is the Prep Checklist as Markdown: same rows, same words."""
from gui.tabs.prep_checklist import prep_summary_markdown, _readiness, row_status


def _opp(opp, share, **kw):
    r = {"opp": opp, "meta_share": share, "real_wr": 0.44, "real_sample": 354, "p_wr": None, "p_n": 0,
         "p_since": (0, 0), "has_plan": False, "draft": False, "pre_ban": True}
    r.update(kw)
    return r


PLAN = {"opponent_archetype": "Four-Color Control", "notes": "keep removal light",
        "play_in": [{"name": "Negate", "qty": 3}], "play_out": ["Shock", "Opt", "Shock"],
        "draw_in": [{"name": "Negate", "qty": 2}], "draw_out": [{"name": "Shock", "qty": 2}]}


def test_summary_carries_every_row_and_the_caveats():
    rows = [_opp("Azorius Momo", 0.113),
            _opp("Jund Sacrifice", 0.097, real_wr=0.54, real_sample=11),
            _opp("Four-Color Control", 0.10, has_plan=True, plan=PLAN, real_wr=0.61, real_sample=672,
                 p_wr=0.5, p_n=4, p_since=(1, 1)),
            _opp("Dimir Midrange", 0.04),
            _opp("Brand New Deck", 0.03, real_wr=None, real_sample=0, pre_ban=False, draft=True)]
    reg = {"plan_issues": [("Rhythm", ["takes out Slight of Hand, which is not in the main deck"])],
           "plans_cov": (2, 12, 0.16), "tested": None,
           "robust": {"per": [("field shown", 0.16, 0.0), ("8+ list events", 0.16, 0.0)],
                      "always_untested": ["Azorius Momo", "Dimir Midrange"], "moves": []}}
    md = prep_summary_markdown("Izzet Prowess", "standard", rows,
                               "Test next: A -- no plan yet, not played (9.0% of the field). Click its row for the plan and a current list.\nField: all events (hover for more). Dashboard switch: All events / Paper / Online.\n\nSecond note.", reg, "2026-12-30")
    lines = md.splitlines()
    assert lines[0] == "# RC prep summary: Izzet Prowess (standard)"
    assert "> Field: all events." in lines and "> Second note." in lines and "hover" not in md and "Dashboard switch" not in md and "Click its row" not in md
    assert "| Azorius Momo | 11.3% | 44% (354), mostly pre-ban | none | no | GAP |" in lines
    assert "| Jund Sacrifice | 9.7% | 54% (11), too few, mostly pre-ban | none | no | GAP |" in lines
    # a saved plan after a ban is not "READY": nothing current says the matchup is winnable
    assert ("| Four-Color Control | 10.0% | 61% (672), mostly pre-ban | 50% (4), since the ban 1-1 | yes | PLAN SET |"
            in lines)
    assert "| Brand New Deck | 3.0% | no results | none | draft | LOW PRIO |" in lines
    assert any(ln.startswith("Status: PLAN SET =") for ln in lines)
    # the build list: 5%+ with no plan, and a deck under 5% that is top-5 in every field reading
    assert "- [ ] Azorius Momo (11.3% of the field, top-5 in every field reading)" in lines
    assert "- [ ] Jund Sacrifice (9.7% of the field)" in lines
    assert "- [ ] Dimir Midrange (4.0% of the field, top-5 in every field reading)" in lines
    assert not any(ln.startswith("- [ ] Brand New Deck") for ln in lines)
    assert "| Dimir Midrange | 4.0% | 44% (354), mostly pre-ban | none | no | GAP |" in lines   # as the screen
    i = lines.index("## Play against first (top-5 in every field reading, never played)")
    assert lines[i + 2: i + 4] == ["- [ ] Azorius Momo", "- [ ] Dimir Midrange"]
    # the plans themselves, play and draw apart when they differ
    j = lines.index("**vs Four-Color Control**")
    assert lines[j + 1: j + 4] == ["- Play: in 3 Negate / out 2 Shock, 1 Opt",
                                   "- Draw: in 2 Negate / out 2 Shock", "- Note: keep removal light"]
    assert "- vs Rhythm: takes out Slight of Hand, which is not in the main deck" in lines
    assert any("2 of 12" in ln for ln in lines)
    assert lines.index("Shares are of published decklists (top finishers), not of everyone who entered.") < j


def test_summary_without_deck_table_row_or_notes():
    plan = {"play_in": ["A"], "play_out": ["B"]}
    md = prep_summary_markdown("Deck", "modern", [_opp("X", 0.02, has_plan=True, plan=plan, pre_ban=False, real_wr=0.6)])
    assert "Build a plan first" not in md and "cannot be done" not in md and "How far" not in md
    assert "| yes | READY |" in md and "- Play and draw: in 1 A / out 1 B" in md


def test_plan_after_a_ban_is_set_not_ready():
    label, why = _readiness(_opp("X", 0.10, has_plan=True, real_wr=0.30, p_since=(2, 1)))
    assert label == "PLAN SET" and "3 of your matches" in why
    assert _readiness(_opp("X", 0.10, has_plan=True, real_wr=0.30, pre_ban=False))[0] == "PLAN"
    assert _readiness(_opp("X", 0.10, has_plan=True, real_wr=0.60, pre_ban=False))[0] == "READY"
    assert _readiness(_opp("X", 0.10))[0] == "GAP"


def test_top5_in_every_field_reading_is_a_gap_under_five_percent():
    r = _opp("Dimir Midrange", 0.048)
    assert _readiness(r)[0] == "LOW PRIO"
    label, why = row_status(r, {"dimir midrange"})
    assert label == "GAP" and "4.8%" in why and "top 5" in why
    assert row_status(r, {"other"})[0] == "LOW PRIO"
    assert row_status(_opp("Dimir Midrange", 0.048, has_plan=True), {"dimir midrange"})[0] == "PLAN SET"
