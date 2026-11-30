"""#73: a scrape stores the canonical archetype label, so re-scraping an event
no longer resets renamed decks to the source's raw name."""
from analysis import archetypes as A
from db.database import get_connection, init_db, upsert_deck


def _event():
    init_db()
    c = get_connection()
    ev = c.execute("INSERT INTO events (source_id, source, name, date, format) "
                   "VALUES ('e1', 'test', 'Event', '2026-10-01', 'modern')").lastrowid
    c.commit()
    c.close()
    return ev


def _stored(deck_id):
    c = get_connection()
    try:
        return c.execute("SELECT archetype FROM decks WHERE id=?", (deck_id,)).fetchone()[0]
    finally:
        c.close()


def test_raw_label_is_stored_canonical_and_survives_a_rescrape():
    ev = _event()
    raw = "Merfolks"
    assert A.canonical_label(raw) == "Merfolk"
    deck = upsert_deck(ev, "d1", "p", raw, 1, "u")
    assert _stored(deck) == "Merfolk"
    assert upsert_deck(ev, "d1", "p", raw, 1, "u") == deck          # re-scrape
    assert _stored(deck) == "Merfolk"
    assert A.apply_normalization(dry_run=True)["changes"] == []     # nothing left to rename


def test_unknown_and_empty_labels_pass_through():
    ev = _event()
    assert _stored(upsert_deck(ev, "d2", "p", "Totally New Brew", 2, "u")) == "Totally New Brew"
    assert _stored(upsert_deck(ev, "d3", "p", "", 3, "u")) == ""
    assert _stored(upsert_deck(ev, "d4", "p", None, 4, "u")) is None
