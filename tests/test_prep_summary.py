"""The RC prep summary is the Prep Checklist as Markdown: same rows, same words."""
from gui.tabs.prep_checklist import prep_summary_markdown


def _opp(opp, share, **kw):
    r = {"opp": opp, "meta_share": share, "real_wr": 0.44, "real_sample": 354, "p_wr": None, "p_n": 0,
         "p_since": (0, 0), "has_plan": False, "draft": False, "pre_ban": True}
    r.update(kw)
    return r


def test_summary_carries_every_row_and_the_caveats():
    rows = [_opp("Azorius Momo", 0.113),
            _opp("Jund Sacrifice", 0.097, real_wr=0.54, real_sample=11),
            _opp("Four-Color Control", 0.10, has_plan=True, real_wr=0.61, real_sample=672, p_wr=0.5, p_n=4, p_since=(1, 1)),
            _opp("Brand New Deck", 0.03, real_wr=None, real_sample=0, pre_ban=False, draft=True)]
    reg = {"plan_issues": [("Rhythm", ["takes out Slight of Hand, which is not in the main deck"])],
           "plans_cov": (2, 12, 0.16), "tested": None,
           "robust": {"per": [("field shown", 0.16, 0.0), ("8+ list events", 0.16, 0.0)],
                      "always_untested": ["Azorius Momo"], "moves": []}}
    md = prep_summary_markdown("Izzet Prowess", "standard", rows, "Field: all events (hover for more).\n\nSecond note.", reg, "2026-12-30")
    lines = md.splitlines()
    assert lines[0] == "# RC prep summary: Izzet Prowess (standard)"
    assert "> Field: all events." in lines and "> Second note." in lines
    assert "| Azorius Momo | 11.3% | 44% (354), mostly pre-ban | none | no | GAP |" in lines
    assert "| Jund Sacrifice | 9.7% | 54% (11), too few, mostly pre-ban | none | no | GAP |" in lines
    assert "| Four-Color Control | 10.0% | 61% (672), mostly pre-ban | 50% (4), since the ban 1-1 | yes | READY |" in lines
    assert "| Brand New Deck | 3.0% | no results | none | draft | LOW PRIO |" in lines
    assert "- Azorius Momo (11.3% of the field)" in lines and "- Brand New Deck (3.0% of the field)" not in lines
    assert "- vs Rhythm: takes out Slight of Hand, which is not in the main deck" in lines
    assert any("never played against: Azorius Momo" in ln for ln in lines)
    assert any("2 of 12" in ln for ln in lines)
    assert "hover" not in md and any(ln.startswith("Status: READY =") for ln in lines)


def test_summary_without_deck_table_row_or_notes():
    md = prep_summary_markdown("Deck", "modern", [_opp("X", 0.02, has_plan=True)])
    assert "Build a plan first" not in md and "cannot be done" not in md and "How far" not in md
    assert md.endswith("not of everyone who entered.\n")
