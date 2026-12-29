"""Card-overlap classifier + label repair: relabels only what is empty or
color-wrong, only on a unanimous similar vote that fits the deck's colors."""
from analysis.card_knn import Index, plays, recolored
from db.database import get_connection, init_db

PROWESS = {"Opt": 4, "Shock": 4, "Stormchaser": 4, "Swiftspear": 4, "Cutter": 4}
ELVES = {"Llanowar Elves": 4, "Elvish Mystic": 4, "Craterhoof": 2, "Collected Company": 4, "Elvish Archdruid": 4}
DATA = [("Opt", "U"), ("Shock", "R"), ("Stormchaser", "U"), ("Swiftspear", "R"), ("Cutter", "R"),
        ("Llanowar Elves", "G"), ("Elvish Mystic", "G"), ("Craterhoof", "G"),
        ("Collected Company", "G"), ("Elvish Archdruid", "G")]


def _deck(c, ev, sid, label, cards, source=None):
    d = c.execute("INSERT INTO decks (event_id, source_id, player, archetype, source_archetype) VALUES (?,?,?,?,?)",
                  (ev, sid, "p", label, source)).lastrowid
    for name, qty in cards.items():
        row = c.execute("SELECT id FROM cards WHERE name=?", (name,)).fetchone()
        cid = row[0] if row else c.execute("INSERT INTO cards (name) VALUES (?)", (name,)).lastrowid
        c.execute("INSERT INTO deck_cards (deck_id, card_id, quantity, is_sideboard) VALUES (?,?,?,0)", (d, cid, qty))
    return d


def _db():
    init_db()
    c = get_connection()
    ev = c.execute("INSERT INTO events (source_id, source, name, date, format) "
                   "VALUES ('e1','test','Event','2026-10-01','standard')").lastrowid
    c.executemany("INSERT INTO card_data (name, color_identity, type_line) VALUES (?,?,'Instant')", DATA)
    for i in range(6):
        _deck(c, ev, f"p{i}", "Izzet Prowess", PROWESS)
        _deck(c, ev, f"e{i}", "Elves", ELVES)
    return c, ev


def _label(deck_id):
    c = get_connection()
    try:
        return c.execute("SELECT archetype FROM decks WHERE id=?", (deck_id,)).fetchone()[0]
    finally:
        c.close()


def test_plays_needs_each_named_color_and_few_off_color_cards():
    assert plays({"U": 8, "R": 12}, "Izzet Prowess") is True
    assert plays({"U": 8, "R": 12}, "Gruul Aggro") is False            # no green
    assert plays({"W": 20, "R": 12}, "Mono White Aggro") is False      # 12 off-color cards
    assert plays({"W": 20, "R": 3}, "Mono White Aggro") is True        # a splash
    assert plays({"G": 30}, "Amulet Titan") is None                    # names no color
    assert plays({"G": 30, "WUBRG": 4, "GW": 6}, "Mono Green Devotion") is True   # castable with green
    assert plays({"B": 20, "BW": 8}, "Abzan Greasefang") is False      # no green card


def test_classify_is_unanimous_color_consistent_and_ignores_mislabeled_neighbours():
    c, ev = _db()
    empty = _deck(c, ev, "x", "", PROWESS)
    wrong = _deck(c, ev, "w", "Gruul Aggro", PROWESS)       # not clean: never a neighbour
    odd = _deck(c, ev, "o", "", {"Opt": 4, "Llanowar Elves": 4, "Craterhoof": 2, "Shock": 4})
    c.commit(); c.close()
    idx = Index("standard")
    assert idx.classify(empty)[0] == "Izzet Prowess"
    assert idx.classify(wrong)[0] == "Izzet Prowess"
    assert idx.classify(odd) is None                         # split vote / low similarity
    assert not idx.is_clean(wrong) and not idx.is_clean(empty)


def test_repair_touches_only_empty_or_color_wrong_labels_and_falls_back_to_source():
    from scripts import repair_labels as RL
    c, ev = _db()
    empty = _deck(c, ev, "x", "", PROWESS)
    wrong = _deck(c, ev, "w", "Gruul Aggro", PROWESS)
    fine = _deck(c, ev, "f", "Izzet Looting",                                # fits its colors: kept
                 {"Opt": 4, "Shock": 4, "Faithless Looting": 4, "Tiger-Seal": 4})
    by_source = _deck(c, ev, "s", "", {"Opt": 4, "Llanowar Elves": 4, "Craterhoof": 2, "Shock": 4},
                      source="Temur Brew")
    c.commit(); c.close()

    changes = {(i, new, rule) for i, _, new, rule, _ in RL.plan("standard")}
    assert changes == {(empty, "Izzet Prowess", "cards"), (wrong, "Izzet Prowess", "cards"),
                       (by_source, "Temur Brew", "source")}
    assert _label(empty) == ""                                               # plan() writes nothing


def test_repair_prefers_a_signature_rule():
    from scripts import repair_labels as RL
    c, ev = _db()
    oculus = _deck(c, ev, "o", "", {"Abhorrent Oculus": 4, "Helping Hand": 4, "Opt": 4})
    c.executemany("INSERT INTO card_data (name, color_identity, type_line) VALUES (?,?,'Creature')",
                  [("Abhorrent Oculus", "U"), ("Helping Hand", "W")])
    c.commit(); c.close()
    assert (oculus, "", "Azorius Oculus", "rules", "") in RL.plan("standard")


def test_crosswalk_has_no_chains_and_targets_are_canonical():
    from analysis.archetypes import canonical_label
    from analysis.label_crosswalk import CROSSWALK
    for fmt, table in CROSSWALK.items():
        for raw, target in table.items():
            assert target not in table, (fmt, raw, target)          # a target is never itself renamed
            assert canonical_label(raw) == raw, (fmt, raw)          # keys are post-canonical labels


def test_recolored_swaps_only_the_color_word():
    assert recolored("Dimir Murktide", {"U": 20, "R": 14, "RU": 4}) == "Izzet Murktide"
    assert recolored("Boros Aggro", {"R": 37}) == "Mono Red Aggro"
    assert recolored("Abzan Greasefang", {"B": 21, "W": 14, "BW": 7}) == "Orzhov Greasefang"
    assert recolored("Izzet Murktide", {"U": 20, "R": 14}) is None       # already right
    assert recolored("Amulet Titan", {"G": 30}) is None                   # names no color
    assert recolored("Dimir Control", {"W": 5, "U": 9, "B": 9, "R": 5}) is None   # four colors: no name


def test_upsert_stores_the_format_crosswalk_name_and_keeps_the_raw_one():
    from db.database import upsert_deck
    init_db()
    c = get_connection()
    mod = c.execute("INSERT INTO events (source_id, source, name, date, format) "
                    "VALUES ('m1','test','M','2026-10-01','modern')").lastrowid
    leg = c.execute("INSERT INTO events (source_id, source, name, date, format) "
                    "VALUES ('l1','test','L','2026-10-01','vintage')").lastrowid
    c.commit(); c.close()
    a = upsert_deck(mod, "d1", "p", "Boros Aggro", 1, "u")
    b = upsert_deck(leg, "d1", "p", "Boros Aggro", 1, "u")          # no Vintage table: unchanged
    c = get_connection()
    rows = dict((r[0], (r[1], r[2])) for r in c.execute("SELECT id, archetype, source_archetype FROM decks"))
    c.close()
    assert rows[a] == ("Boros Energy", "Boros Aggro") and rows[b] == ("Boros Aggro", "Boros Aggro")


def test_crosswalk_plan_renames_only_decks_that_resemble_the_target(monkeypatch):
    from analysis import label_crosswalk as X
    from scripts import repair_labels as RL
    monkeypatch.setitem(X.CROSSWALK, "standard", {"Spells": "Izzet Prowess"})
    c, ev = _db()
    same = _deck(c, ev, "s", "Spells", PROWESS)
    other = _deck(c, ev, "o", "Spells", ELVES)             # an old meaning of the name
    c.commit(); c.close()
    assert {(i, new) for i, _, new, _, _ in RL.crosswalk_plan("standard")} == {(same, "Izzet Prowess")}


def test_signature_rule_is_rejected_when_its_name_does_not_fit_the_colors():
    from analysis.archetype_classifier import classify_by_cards
    deck = {"Abhorrent Oculus": 4, "Helping Hand": 4}
    init_db()
    assert classify_by_cards(deck, "standard") == "Azorius Oculus"        # no color data: no check
    c = get_connection()
    c.executemany("INSERT INTO card_data (name, color_identity, type_line) VALUES (?,?,'Creature')",
                  [("Abhorrent Oculus", "G"), ("Helping Hand", "G")])      # pretend both are green
    c.commit(); c.close()
    assert classify_by_cards(deck, "standard") is None


def test_a_pasted_list_is_classified_by_card_overlap():
    from analysis import card_knn
    from analysis.knn_classifier import hybrid_classify
    c, ev = _db()
    c.commit(); c.close()
    card_knn._INDEXES.clear()
    assert hybrid_classify(dict(PROWESS), "standard") == "Izzet Prowess"
    assert card_knn.classify_cards({"Opt": 4, "Llanowar Elves": 4, "Craterhoof": 2, "Shock": 4}, "standard") is None
    card_knn._INDEXES.clear()
