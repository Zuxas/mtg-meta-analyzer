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
