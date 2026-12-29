"""KNN trains on canonical labels, and the unlabeled-deck backfill only writes
unanimous votes and never replaces a curated label."""
import numpy as np

from analysis import knn_classifier as K
from db.database import get_connection, init_db


def _deck(c, ev, sid, label, cards):
    d = c.execute("INSERT INTO decks (event_id, source_id, player, archetype) VALUES (?,?,?,?)",
                  (ev, sid, "p", label)).lastrowid
    for name, qty in cards.items():
        cid = c.execute("SELECT id FROM cards WHERE name=?", (name,)).fetchone()
        cid = cid[0] if cid else c.execute("INSERT INTO cards (name) VALUES (?)", (name,)).lastrowid
        c.execute("INSERT INTO deck_cards (deck_id, card_id, quantity, is_sideboard) VALUES (?,?,?,0)",
                  (d, cid, qty))
    return d


def _db():
    init_db()
    c = get_connection()
    ev = c.execute("INSERT INTO events (source_id, source, name, date, format) "
                   "VALUES ('e1','test','Event','2026-10-01','pioneer')").lastrowid
    return c, ev


def _label(deck_id):
    c = get_connection()
    try:
        return c.execute("SELECT archetype FROM decks WHERE id=?", (deck_id,)).fetchone()[0]
    finally:
        c.close()


def test_training_set_uses_canonical_labels_and_skips_junk(monkeypatch):
    c, ev = _db()
    for i in range(5):
        _deck(c, ev, f"a{i}", "Izzet Phoenix", {"Arclight Phoenix": 4})
        _deck(c, ev, f"b{i}", "Arclight Phoenix", {"Arclight Phoenix": 4})
    for i in range(12):
        _deck(c, ev, f"j{i}", "", {"Island": 20})
    c.commit(); c.close()
    from analysis import card_embeddings as ce
    monkeypatch.setattr(ce, "is_available", lambda: True)
    monkeypatch.setattr(ce, "deck_embedding", lambda cards: np.ones(4))
    X, y, valid = K.build_training_set("pioneer")
    # 5 + 5 spellings merge into one 10-deck class; the unlabeled decks are not a class
    assert set(y) == {"Arclight Phoenix"} and len(y) == 10


def test_backfill_writes_only_confident_votes_and_only_onto_junk(monkeypatch):
    c, ev = _db()
    sure = _deck(c, ev, "s", "", {"Arclight Phoenix": 4})
    unsure = _deck(c, ev, "u", "", {"Island": 20})
    curated = _deck(c, ev, "k", "Lotus Combo", {"Arclight Phoenix": 4})
    c.commit(); c.close()
    monkeypatch.setattr(
        K, "classify_deck",
        lambda cards, fmt: ("Izzet Phoenix", 1.0) if "Arclight Phoenix" in cards else ("Mono Blue", 0.8))

    dry = K.backfill_junk_labels("pioneer")
    assert [(d, lab) for d, _, lab, _ in dry] == [(sure, "Izzet Phoenix")]
    assert _label(sure) == ""                                   # dry run wrote nothing

    K.backfill_junk_labels("pioneer", commit=True)
    assert _label(sure) == "Arclight Phoenix"                   # stored canonical
    assert _label(unsure) == ""                                 # 4/5 is not enough
    assert _label(curated) == "Lotus Combo"                     # never replaced


def test_fill_empty_takes_the_source_label_and_leaves_curated_rows():
    from scripts.backfill_source_labels import fill_empty
    c, ev = _db()
    empty = _deck(c, ev, "s", "", {"Arclight Phoenix": 4})
    curated = _deck(c, ev, "k", "Lotus Combo", {"Lotus Field": 4})
    nosrc = _deck(c, ev, "n", "", {"Island": 20})
    c.execute("UPDATE decks SET source_archetype='Izzet Phoenix' WHERE id IN (?, ?)", (empty, curated))
    c.commit(); c.close()

    assert fill_empty("pioneer") == [(empty, "Arclight Phoenix")]
    assert _label(empty) == ""                                  # dry run
    fill_empty("pioneer", commit=True)
    assert _label(empty) == "Arclight Phoenix"
    assert _label(curated) == "Lotus Combo"
    assert _label(nosrc) == ""


def test_color_audit_flags_a_label_naming_an_unplayed_color():
    from scripts.audit_label_colors import label_colors, suspects
    assert label_colors("Gruul Aggro") == "RG" and label_colors("Mono-Red Aggro") == "R"
    assert label_colors("Amulet Titan") is None
    c, ev = _db()
    wrong = _deck(c, ev, "w", "Gruul Aggro", {"Opt": 4, "Shock": 4})
    right = _deck(c, ev, "r", "Izzet Prowess", {"Opt": 4, "Shock": 4})
    c.executemany("INSERT INTO card_data (name, color_identity, type_line) VALUES (?,?,?)",
                  [("Opt", "U", "Instant"), ("Shock", "R", "Instant")])
    c.commit(); c.close()
    bad, checked, _ = suspects()
    assert [b[0] for b in bad] == [wrong] and sum(checked.values()) == 2


def test_fix_color_conflicts_moves_only_wrong_color_labels_with_a_fitting_source():
    from scripts.backfill_source_labels import fix_color_conflicts
    c, ev = _db()
    wrong = _deck(c, ev, "w", "Gruul Aggro", {"Opt": 4, "Shock": 4})        # source fits -> moves
    specific = _deck(c, ev, "s", "Izzet Looting", {"Opt": 4, "Shock": 4})   # both fit -> stays
    nofit = _deck(c, ev, "n", "Gruul Aggro", {"Opt": 4, "Shock": 4})        # source also wrong -> stays
    c.executemany("INSERT INTO card_data (name, color_identity, type_line) VALUES (?,?,?)",
                  [("Opt", "U", "Instant"), ("Shock", "R", "Instant")])
    c.execute("UPDATE decks SET source_archetype='Izzet Aggro' WHERE id IN (?, ?)", (wrong, specific))
    c.execute("UPDATE decks SET source_archetype='Selesnya Aggro' WHERE id=?", (nofit,))
    c.commit(); c.close()

    assert fix_color_conflicts() == [(wrong, "Gruul Aggro", "Izzet Aggro")]
    assert _label(wrong) == "Gruul Aggro"                       # dry run
    fix_color_conflicts(commit=True)
    assert (_label(wrong), _label(specific), _label(nofit)) == ("Izzet Aggro", "Izzet Looting", "Gruul Aggro")
