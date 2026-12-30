"""Preparation robustness: the same deck against three readings of the field."""
from gui.tabs.prep_checklist import robustness, robustness_text, plan_coverage

PLAN = lambda opp: {"opponent_archetype": opp, "play_in": ["1 X"], "play_out": ["1 Y"]}
PAPER = [("Affinity", 0.10), ("Energy", 0.09), ("Tron", 0.09), ("Zoo", 0.05), ("Mine", 0.04)]
BIG = [("Energy", 0.11), ("Affinity", 0.09), ("Tron", 0.08), ("Dimir", 0.06), ("Mine", 0.04)]
POOLED = [("Tron", 0.11), ("Energy", 0.10), ("Affinity", 0.08), ("Dimir", 0.03)]
FIELDS = {"paper": PAPER, "8+": BIG, "pooled": POOLED}
MATCHES = [{"opp_deck": "Tron", "source": "manual", "event_name": "RCQ"}]


def test_first_field_equals_the_single_field_coverage():
    plans = [PLAN("Affinity"), PLAN("Zoo")]
    rb = robustness(FIELDS, plans, MATCHES, "Mine")
    assert rb["per"][0][0] == "paper"
    assert abs(rb["per"][0][1] - plan_coverage(PAPER, plans, "Mine")[2]) < 1e-9      # 0.15
    assert abs(rb["per"][1][1] - 0.09) < 1e-9 and abs(rb["per"][2][1] - 0.08) < 1e-9  # Zoo absent elsewhere
    assert [round(t, 2) for _l, _p, t in rb["per"]] == [0.09, 0.08, 0.11]              # only Tron played


def test_always_untested_and_moves():
    rb = robustness(FIELDS, [], MATCHES, "Mine")
    assert rb["always_untested"] == ["Affinity", "Energy"]      # top of every field, Tron was played
    assert ("Dimir", 3.0, 6.0) in [(d, round(lo, 1), round(hi, 1)) for d, lo, hi in rb["moves"]]
    assert all(d != "Mine" for d, _lo, _hi in rb["moves"])
    short, tip = robustness_text(rb)
    assert short.startswith("if the field differs: 0% (8+), 0% (pooled)")
    assert "never played against: Affinity, Energy" in tip and "Dimir 3.0-6.0%" in tip


def test_needs_two_fields():
    assert robustness({"paper": PAPER}, [], [], "Mine") == {}
    assert robustness({"paper": PAPER, "8+": []}, [], [], "Mine") == {}
    assert robustness_text({}) == ("", "")
