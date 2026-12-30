"""A sideboard plan must be possible with the saved 75."""
from gui.tabs.prep_checklist import plan_issues, plans_issues

MAIN = {"Thoughtseize": 4, "Teferi, Time Raveler": 2, "Solitude": 4}
SIDE = {"Wrath of the Skies": 2, "Pest Control": 1, "Consign to Memory": 3}


def _plan(i, o, di=None, do=None, opp="Affinity"):
    return {"opponent_archetype": opp, "play_in": i, "play_out": o,
            "draw_in": i if di is None else di, "draw_out": o if do is None else do}


def test_sound_plan_has_no_issues():
    p = _plan(["Wrath of the Skies", "Wrath of the Skies", "Pest Control"],
              ["thoughtseize", "Thoughtseize", "Teferi, Time Raveler"])
    assert plan_issues(p, MAIN, SIDE) == []


def test_missing_and_too_many_cards_and_unequal_counts():
    p = _plan(["Wrath of the Skies"] * 3 + ["Stony Silence"], ["Fury", "Solitude"])
    iss = plan_issues(p, MAIN, SIDE)
    assert "brings in 3 Wrath of the Skies, the sideboard has 2" in iss
    assert "brings in Stony Silence, which is not in the sideboard" in iss
    assert "takes out Fury, which is not in the main deck" in iss
    assert "4 in but 2 out" in iss
    assert len(iss) == 4                                    # identical on the draw: said once


def test_draw_side_checked_separately():
    p = _plan(["Pest Control"], ["Solitude"], di=["Pest Control"], do=["Fury"])
    iss = plan_issues(p, MAIN, SIDE)
    assert iss == ["takes out Fury, which is not in the main deck (on the draw)"]


def test_plans_issues_lists_only_broken_plans():
    good = _plan(["Pest Control"], ["Solitude"], opp="Zoo")
    bad = _plan(["Stony Silence"], ["Solitude"], opp="Affinity")
    assert plans_issues([good, bad], MAIN, SIDE) == [
        ("Affinity", ["brings in Stony Silence, which is not in the sideboard"])]
