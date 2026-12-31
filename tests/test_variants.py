"""Builds of an archetype grouped by maindeck card replacements (analysis/variants.py)."""
from analysis.variants import list_distance, group_variants, distinguishing_cards

CORE = {"Guide of Souls": 4, "Ocelot Pride": 4, "Ajani": 4, "Lightning Bolt": 4, "Plains": 8}


def _deck(i, **swap):
    main = dict(CORE)
    main.update(swap)
    return {"id": i, "main": {c: n for c, n in main.items() if n}}


def test_distance_is_the_number_of_card_replacements():
    a, b = _deck(1, **{"Blood Moon": 4}), _deck(2, **{"Ranger-Captain": 3, "Blood Moon": 1})
    assert list_distance(a["main"], a["main"]) == 0
    assert list_distance(a["main"], b["main"]) == 3          # 3 Blood Moon became 3 Ranger-Captain
    assert list_distance({}, {"X": 4}) == 2


def test_two_builds_and_noise():
    moon = [_deck(i, **{"Blood Moon": 4, "Pyromancer": 2 + i % 2}) for i in range(8)]
    ranger = [_deck(100 + i, **{"Ranger-Captain": 4, "Thraben Charm": 8, "Plains": 0 + i % 2}) for i in range(6)]
    odd = [_deck(200, **{"Emrakul": 20, "Plains": 0}), _deck(201, **{"Storm Crow": 22, "Ajani": 0})]
    out = group_variants(moon + ranger + odd)
    assert out["total"] == 16 and [len(v["members"]) for v in out["variants"]] == [8, 6]
    assert {m["id"] for m in out["variants"][0]["members"]} == set(range(8))
    assert out["variants"][0]["center"] in moon               # a list someone registered
    assert abs(out["outside"] - 2 / 16) < 1e-9
    top = distinguishing_cards(out["variants"][0]["members"], ranger + odd)
    assert any(c == "Blood Moon" and a == 4 and b == 0 for c, a, b in top)
    assert all(abs(a - b) >= 1 for _, a, b in top)


def test_one_build_and_too_few_lists():
    same = [_deck(i, **{"Blood Moon": 3 + i % 2}) for i in range(10)]
    out = group_variants(same)
    assert len(out["variants"]) == 1 and out["variants"][0]["share"] == 1.0 and out["outside"] == 0.0
    few = group_variants([_deck(1), _deck(2)])
    assert few["variants"] == [] and few["outside"] == 1.0 and few["total"] == 2
    assert group_variants([]) == {"variants": [], "total": 0, "outside": 0.0}


def test_builds_html_names_each_build_and_what_is_left_out():
    from gui.tabs.prep_checklist import builds_html
    def full(i, online, **swap):
        d = _deck(i, **swap)
        d.update(player=f"P{i}", placement=1, event="Some Event", event_date="2026-12-10",
                 online=online, side=[[2, "Wear / Tear"]] + ([[3, "Relic"]] if i >= 100 else []))
        return d
    a = [full(i, i % 2 == 0, **{"Mind Stone": 4, "Chalice": 3}) for i in range(8)]
    b = [full(100 + i, True, **{"Talisman": 4, "Mycospawn": 4, "Boulder": 3, "Plains": 2}) for i in range(6)]
    odd = [full(200, False, **{"Emrakul": 20, "Plains": 0})]
    html = builds_html("Eldrazi Tron", a + b + odd, "since the 2026-11-30 ban")
    assert "Builds of Eldrazi Tron since the 2026-11-30 ban (15 lists)" in html
    assert "Build A: 53% of lists" in html and "paper 4 / online 4" in html
    assert "Build B: 40% of lists" in html and "Mind Stone" in html and "Talisman" in html
    assert "7% of lists fit neither" in html and "Ordered by paper" not in html and "Wear / Tear" in html
    one = builds_html("Boros Energy", a + odd, "since the 2026-11-30 ban")
    assert "One build: 89% of the 9 lists" in one and "Build B" not in one
    assert builds_html("Rare Deck", a[:3], "since the 2026-11-30 ban") == ""      # too few lists
    assert "Sideboard copies that set it apart: Relic 3.0 (other builds 0.0)" in html
    note = "Your plan is for Eldrazi Tron as a whole: it has not been checked against these builds."
    assert note not in html
    assert note in builds_html("Eldrazi Tron", a + b + odd, "x", plan_note=True)
    assert "Your plan is for" not in builds_html("Boros Energy", a + odd, "x", plan_note=True)    # one build
    named = builds_html("Eldrazi Tron", a + b + odd, "x", plan_note="Mind Stone")
    assert "written for <b>Mind Stone</b>" in named and "as a whole" not in named
    # paper first: the build paper players register leads even when it is the smaller one
    b2 = [full(300 + i, False, **{"Talisman": 4, "Mycospawn": 4, "Boulder": 3, "Plains": 2}) for i in range(6)]
    pf = builds_html("Eldrazi Tron", a + b2, "since the 2026-11-30 ban", paper_first=True)
    assert "Ordered by paper lists (10 of the 14" in pf
    assert pf.index("Build A: 6 of the 10 paper lists, 43% of all lists") < pf.index("Build B: 4 of the 10 paper lists")
    assert "Ordered by paper" not in builds_html("Boros Energy", a + odd, "x", paper_first=True)   # one build
    pf2 = builds_html("Eldrazi Tron", a + b2 + odd, "x", paper_first=True)     # the odd list is paper
    assert "7% of lists (1 of the 11 paper lists) fit neither" in pf2
    assert "not settled" not in pf2 and "Most central paper list" not in pf2
    # most paper lists fit no build: say so, and show the paper list nearest the others
    stray = [full(400 + i, False, **{f"Odd{i}": 20, "Plains": 0}) for i in range(7)]
    un = builds_html("Eldrazi Tron", a + b + stray, "x", paper_first=True, skipped=1)
    assert "(21 lists; 1 incomplete list left out)" in un
    assert "Paper lists of Eldrazi Tron are not settled: 7 of the 11 fit no build below" in un
    assert "Most central paper list</b> (4 of the 11 paper lists" in un and "Ordered by paper" not in un


def test_complete_drops_partial_lists():
    from analysis.variants import complete
    assert complete([{"main": {"A": 60}}, {"main": {"A": 12}}]) == [{"main": {"A": 60}}]


def test_gauntlet_central_deck_prefers_the_paper_build(monkeypatch):
    from datetime import date
    import analysis.variants as av
    from analysis.gauntlet import central_deck

    def full(i, online, **swap):
        d = _deck(i, **swap)
        d["main"]["Mountain"] = 40          # a whole maindeck, so complete() keeps it
        d.update(player=f"P{i}", placement=2, event="Ev", event_date="2026-12-10", url="u",
                 online=online, side=[[2, "Wear / Tear"]])
        return d
    online = [full(i, True, **{"Mind Stone": 4, "Chalice": 3}) for i in range(8)]
    paper = [full(100 + i, False, **{"Talisman": 4, "Mycospawn": 4, "Boulder": 3, "Plains": 2}) for i in range(5)]
    monkeypatch.setattr(av, "archetype_lists", lambda *a, **k: online + paper)
    d = central_deck(None, "modern", "Eldrazi Tron", date(2026, 12, 1), date(2026, 12, 30))
    assert d["deck_id"] >= 100 and "main paper build: 5 of 13 lists within 5 cards; covers 5 of 5 paper lists" in d["note"]
    assert [4, "Talisman"] in d["main"] and "Sideboard\n2 Wear / Tear" in d["text"]
    big = central_deck(None, "modern", "Eldrazi Tron", date(2026, 12, 1), date(2026, 12, 30), paper_first=False)
    assert big["deck_id"] < 100 and "the biggest build: 8 of 13" in big["note"]
    monkeypatch.setattr(av, "archetype_lists", lambda *a, **k: online[:3])
    assert central_deck(None, "modern", "X", date(2026, 12, 1), date(2026, 12, 30)) is None


def test_gauntlet_central_deck_reports_paper_cover(monkeypatch):
    from datetime import date
    import analysis.variants as av
    from analysis.gauntlet import central_deck

    def full(i, online, **swap):
        d = _deck(i, **swap)
        d["main"]["Mountain"] = 40
        d.update(player=f"P{i}", placement=2, event="Ev", event_date="2026-12-10", url="u",
                 online=online, side=[])
        return d
    online = [full(i, True, **{"Mind Stone": 4, "Chalice": 3}) for i in range(8)]
    near = [full(50 + i, False, **{"Mind Stone": 4, "Chalice": 3}) for i in range(2)]
    # five paper lists alike among themselves, too few to be a build of the whole sample
    alike = [full(100 + i, False, **{"Karn": 12, "Plains": 0, "Ajani": 0}) for i in range(3)]
    stray = [full(200 + i, False, **{f"Odd{i}": 20, "Plains": 0}) for i in range(4)]
    lists = online + near + alike + stray
    monkeypatch.setattr(av, "archetype_lists", lambda *a, **k: lists)
    d = central_deck(None, "modern", "Eldrazi Tron", date(2026, 12, 1), date(2026, 12, 30))
    assert d["paper_cover"] == [2, 9] and "covers 2 of 9 paper lists" in d["note"]
    assert d["paper_alt"]["deck_id"] >= 100 and d["paper_alt"]["paper_cover"] == [3, 9]
    assert [12, "Karn"] in d["paper_alt"]["main"]
    assert d["paper_alt"]["together"] == [5, 9]              # 2 near the first list + 3 new ones
    # the first list near NO paper list: still name a paper list, even if the rest are scattered
    monkeypatch.setattr(av, "archetype_lists", lambda *a, **k: online + stray + alike[:1])
    lone = central_deck(None, "modern", "Eldrazi Tron", date(2026, 12, 1), date(2026, 12, 30))
    assert lone["paper_cover"] == [0, 5] and lone["paper_alt"]["together"] == [1, 5]
    monkeypatch.setattr(av, "archetype_lists", lambda *a, **k: lists)
    monkeypatch.setattr(av, "archetype_lists", lambda *a, **k: online + near + near[:1] * 0 + alike[:0])
    ok = central_deck(None, "modern", "Eldrazi Tron", date(2026, 12, 1), date(2026, 12, 30))
    assert ok["paper_cover"] == [2, 2] and "paper_alt" not in ok
