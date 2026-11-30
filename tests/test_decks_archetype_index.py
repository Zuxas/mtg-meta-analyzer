"""#68: per-archetype deck lookups use an index instead of scanning `decks`."""
from db.database import get_connection, init_db


def test_archetype_lookup_uses_the_index():
    init_db()
    c = get_connection()
    try:
        plan = " ".join(r[3] for r in c.execute(
            "EXPLAIN QUERY PLAN SELECT dc.card_id FROM decks d "
            "JOIN deck_cards dc ON dc.deck_id = d.id WHERE d.archetype = ?", ("Merfolk",)))
    finally:
        c.close()
    assert "idx_decks_arch" in plan, plan
    assert "SCAN d" not in plan and "SCAN decks" not in plan, plan
