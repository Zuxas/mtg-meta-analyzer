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


def _set_label(deck_id, label, source=...):
    c = get_connection()
    if source is ...:
        c.execute("UPDATE decks SET archetype=? WHERE id=?", (label, deck_id))
    else:
        c.execute("UPDATE decks SET archetype=?, source_archetype=? WHERE id=?",
                  (label, source, deck_id))
    c.commit()
    c.close()


def _source(deck_id):
    c = get_connection()
    try:
        return c.execute("SELECT source_archetype FROM decks WHERE id=?", (deck_id,)).fetchone()[0]
    finally:
        c.close()


def test_rescrape_keeps_a_classified_or_hand_fixed_label():
    # mtgtop8 reclassifies junk labels ("Decklist") by cards AFTER the upsert;
    # a re-scrape must not reset that back to the raw junk name.
    ev = _event()
    deck = upsert_deck(ev, "d5", "p", "Decklist", 5, "u")
    assert _source(deck) == "Decklist"
    _set_label(deck, "Murktide Regent")                  # classifier / hand fix
    upsert_deck(ev, "d5", "p", "Decklist", 5, "u")
    assert _stored(deck) == "Murktide Regent"
    assert _source(deck) == "Decklist"


def test_a_source_relabel_refreshes_the_raw_label_but_keeps_a_curated_one():
    ev = _event()
    deck = upsert_deck(ev, "d6", "p", "Decklist", 6, "u")
    _set_label(deck, "Murktide Regent")
    upsert_deck(ev, "d6", "p", "Merfolks", 6, "u")        # source changed its label
    assert _stored(deck) == "Murktide Regent"
    assert _source(deck) == "Merfolks"


def test_junk_or_empty_stored_label_takes_the_incoming_one():
    ev = _event()
    deck = upsert_deck(ev, "d9", "p", "Decklist", 9, "u")
    upsert_deck(ev, "d9", "p", "UW Control", 9, "u")
    assert _stored(deck) == "Azorius Control"
    _set_label(deck, "")
    upsert_deck(ev, "d9", "p", "Merfolks", 9, "u")
    assert _stored(deck) == "Merfolk"


def test_pre_migration_rows():
    ev = _event()
    a = upsert_deck(ev, "d7", "p", "Decklist", 7, "u")
    _set_label(a, "Some Local Brew", source=None)         # curated, outside the alias list
    upsert_deck(ev, "d7", "p", "Merfolks", 7, "u")
    assert _stored(a) == "Some Local Brew"
    b = upsert_deck(ev, "d8", "p", "Merfolks", 8, "u")
    _set_label(b, "Merfolks", source=None)                # old raw alias, pre-#73
    upsert_deck(ev, "d8", "p", "Merfolks", 8, "u")
    assert _stored(b) == "Merfolk"
    c = upsert_deck(ev, "d10", "p", "Decklist", 10, "u")
    _set_label(c, "Decklist", source=None)                # old junk placeholder
    upsert_deck(ev, "d10", "p", "UW Control", 10, "u")
    assert _stored(c) == "Azorius Control"


def test_a_concurrent_edit_between_scrapes_is_not_undone():
    # The merge runs inside the UPSERT, so an edit committed by another
    # connection just before it is what the merge sees (Codex repro).
    ev = _event()
    deck = upsert_deck(ev, "d11", "p", "Decklist", 11, "u")
    _set_label(deck, "Murktide Regent")                   # other connection, committed
    upsert_deck(ev, "d11", "p", "Decklist", 11, "u")
    assert _stored(deck) == "Murktide Regent"


def test_spicerack_reordered_standings_do_not_transfer_labels(monkeypatch):
    # Spicerack keys decks by tournament+rank: when standings change, a slot gets
    # a new player + decklist and must not inherit the old occupant's label
    # (Codex round 4). An unchanged slot keeps its curated label.
    from scrapers import spicerack_scraper as S
    init_db()
    lists = {"mox/alice": ({"Island": 60}, {}), "mox/bob": ({"Mountain": 60}, {}),
             "mox/cara": ({"Forest": 60}, {})}
    standings = [{"name": "Alice", "decklist": "mox/alice"},
                 {"name": "Bob", "decklist": "mox/bob"},
                 {"name": "Cara", "decklist": "mox/cara"}]
    t = {"TID": "77", "tournamentName": "RCQ", "players": 3, "startDate": 1764000000}
    monkeypatch.setattr(S, "fetch_moxfield_deck", lambda url: lists[url])
    monkeypatch.setattr(S, "REQUEST_DELAY", 0)
    monkeypatch.setattr(S, "fetch_tournaments",
                        lambda fmt, days: [dict(t, standings=standings)])
    S.scrape_format("Modern")

    def by_player():
        c = get_connection()
        try:
            return {p: (a, d) for p, a, d in c.execute(
                "SELECT player, archetype, id FROM decks WHERE source_id LIKE 'spicerack-77-%'")}
        finally:
            c.close()
    ids = by_player()
    for player, label in (("Alice", "Merfolk"), ("Bob", "Burn"), ("Cara", "Amulet Titan")):
        _set_label(ids[player][1], label)                  # KNN / hand fix

    standings[0], standings[1] = standings[1], standings[0]   # Alice/Bob swap ranks
    S.scrape_format("Modern")
    after = by_player()
    assert after["Bob"][0] in (None, "")                   # took the incoming (empty) label
    assert after["Alice"][0] in (None, "")
    assert after["Cara"][0] == "Amulet Titan"              # unchanged slot keeps its label


def test_a_player_name_fix_alone_keeps_the_curated_label():
    # Stable-ID sources: a corrected player name (same deck url) is the same deck.
    ev = _event()
    deck = upsert_deck(ev, "d14", "p", "Decklist", 14, "u")
    _set_label(deck, "Murktide Regent")
    upsert_deck(ev, "d14", "P. Fixed", "Decklist", 14, "u")
    assert _stored(deck) == "Murktide Regent"


def test_stable_id_keeps_the_label_even_when_player_and_url_both_change():
    # Codex round 5: only slot-keyed (Spicerack) writes reset on a slot change;
    # a stable source deck ID is the same deck whatever metadata changed.
    ev = _event()
    deck = upsert_deck(ev, "d15", "A. Player", "UW Control", 15, "?e=7&d=123")
    _set_label(deck, "Local Brew")
    upsert_deck(ev, "d15", "Alice Player", "UW Control", 15, "?d=123&e=7")
    assert _stored(deck) == "Local Brew"
    c = get_connection()
    try:
        assert tuple(c.execute("SELECT player, url FROM decks WHERE id=?", (deck,)).fetchone()) \
            == ("Alice Player", "?d=123&e=7")                 # metadata still refreshed
    finally:
        c.close()


def test_slot_keyed_url_only_change_keeps_the_label():
    ev = _event()
    deck = upsert_deck(ev, "s1", "Alice", None, 1, "mox/a", slot_keyed=True)
    _set_label(deck, "Merfolk")
    upsert_deck(ev, "s1", "Alice", None, 1, "mox/a-rehosted", slot_keyed=True)
    assert _stored(deck) == "Merfolk"                       # same player: a rehost
    upsert_deck(ev, "s1", "Bob", None, 1, "mox/b", slot_keyed=True)
    assert _stored(deck) is None                            # new occupant: incoming label


def test_classifier_write_only_fills_junk():
    from db.database import set_label_if_junk
    ev = _event()
    deck = upsert_deck(ev, "d12", "p", "Decklist", 12, "u")
    set_label_if_junk(deck, "Murktide Regent")
    assert _stored(deck) == "Murktide Regent"
    set_label_if_junk(deck, "Merfolk")                     # stored label is curated now
    assert _stored(deck) == "Murktide Regent"


def test_mtgtop8_rescrape_keeps_a_curated_label(monkeypatch):
    # Same-label re-scrape through the scraper entry point: the raw label is
    # junk, so the card classifier runs, but it must not replace the curated one.
    import sys, types
    from scrapers import mtgtop8
    ev_row = {"source_id": "e1", "name": "Event", "date": "2026-10-01", "url": "u"}
    dk = {"source_id": "d13", "player": "p", "archetype": "Decklist", "placement": 1,
          "url": "du"}
    monkeypatch.setattr(mtgtop8, "scrape_format_events", lambda *a, **k: [ev_row])
    monkeypatch.setattr(mtgtop8, "scrape_event_decks", lambda *a, **k: [dict(dk)])
    monkeypatch.setattr(mtgtop8, "scrape_deck_cards",
                        lambda *a, **k: ({"Island": 60}, {}))
    monkeypatch.setitem(sys.modules, "analysis.archetype_classifier",
                        types.SimpleNamespace(classify_by_cards=lambda *a, **k: "Merfolk"))
    init_db()
    mtgtop8.run("modern", max_events=1)
    c = get_connection()
    deck = c.execute("SELECT id FROM decks WHERE source_id='d13'").fetchone()[0]
    c.close()
    assert _stored(deck) == "Merfolk"                      # first scrape: junk filled
    _set_label(deck, "Murktide Regent")                    # hand fix
    dk.update(player="P. Renamed", url="du-reordered")      # same deck ID, new metadata
    mtgtop8.run("modern", max_events=1)
    assert _stored(deck) == "Murktide Regent"


def test_classifier_alias_is_stored_canonical(monkeypatch):
    # Codex round 6: the card classifier returns "Mono-Blue Merfolk" (an alias);
    # storing it verbatim left a pending rename in the nightly dry run.
    import sys, types
    from scrapers import mtgtop8
    assert A.canonical_label("Mono-Blue Merfolk") == "Merfolk"
    ev_row = {"source_id": "e1", "name": "Event", "date": "2026-10-01", "url": "u"}
    dk = {"source_id": "d16", "player": "p", "archetype": "Decklist", "placement": 1,
          "url": "du"}
    monkeypatch.setattr(mtgtop8, "scrape_format_events", lambda *a, **k: [ev_row])
    monkeypatch.setattr(mtgtop8, "scrape_event_decks", lambda *a, **k: [dict(dk)])
    monkeypatch.setattr(mtgtop8, "scrape_deck_cards",
                        lambda *a, **k: ({"Lord of Atlantis": 4, "Island": 56}, {}))
    monkeypatch.setitem(sys.modules, "analysis.archetype_classifier",
                        types.SimpleNamespace(classify_by_cards=lambda *a, **k: "Mono-Blue Merfolk"))
    init_db()
    mtgtop8.run("modern", max_events=1)
    c = get_connection()
    deck = c.execute("SELECT id FROM decks WHERE source_id='d16'").fetchone()[0]
    c.close()
    assert (_stored(deck), _source(deck)) == ("Merfolk", "Decklist")
    # (raw, canonical, n_decks, n_seats): no pending deck mapping
    assert [ch for ch in A.apply_normalization(dry_run=True)["changes"] if ch[2]] == []


def test_unknown_and_empty_labels_pass_through():
    ev = _event()
    assert _stored(upsert_deck(ev, "d2", "p", "Totally New Brew", 2, "u")) == "Totally New Brew"
    assert _stored(upsert_deck(ev, "d3", "p", "", 3, "u")) == ""
    assert _stored(upsert_deck(ev, "d4", "p", None, 4, "u")) is None


def test_placeholder_variants_are_junk_but_unknown_curated_names_are_kept():
    # Codex round 2: " decklist " and whitespace-only must count as placeholders
    # in both the merge and the classifier write.
    from db.database import set_label_if_junk
    ev = _event()
    a = upsert_deck(ev, "d20", "p", "Decklist", 20, "u")
    _set_label(a, " decklist ", source=None)
    upsert_deck(ev, "d20", "p", "UW Control", 20, "u")
    assert _stored(a) == "Azorius Control"
    b = upsert_deck(ev, "d21", "p", "Decklist", 21, "u")
    _set_label(b, "   ")
    upsert_deck(ev, "d21", "p", "Merfolks", 21, "u")
    assert _stored(b) == "Merfolk"
    c = upsert_deck(ev, "d22", "p", "Decklist", 22, "u")
    _set_label(c, "  OTHERS ")
    set_label_if_junk(c, "Murktide Regent")
    assert _stored(c) == "Murktide Regent"
    set_label_if_junk(c, "Merfolk")                       # now curated: untouched
    assert _stored(c) == "Murktide Regent"
    d = upsert_deck(ev, "d23", "p", "Decklist", 23, "u")
    _set_label(d, "Some Local Brew")
    upsert_deck(ev, "d23", "p", "UW Control", 23, "u")
    assert _stored(d) == "Some Local Brew"


def test_sql_and_python_share_one_placeholder_predicate():
    # Codex round 3: SQLite TRIM only strips spaces, so tab/newline/NBSP-padded
    # placeholders slipped past set_label_if_junk and the Settings selection.
    from db.database import register_label_functions, set_label_if_junk
    ev = _event()
    variants = ["\tOTHERS\n", "\t", " Decklist ", "", None]
    ids = []
    for i, label in enumerate(variants):
        d = upsert_deck(ev, f"j{i}", "p", "Decklist", 30 + i, "u")
        _set_label(d, label)
        ids.append(d)
    brew = upsert_deck(ev, "jb", "p", "Decklist", 40, "u")
    _set_label(brew, "Local Brew")
    c = register_label_functions(get_connection())
    picked = {r[0] for r in c.execute("SELECT id FROM decks WHERE is_junk(archetype)")}
    c.close()
    assert picked == set(ids)                              # same rows the Settings pass selects
    for d in ids + [brew]:
        set_label_if_junk(d, "Azorius Control")
    assert [_stored(d) for d in ids] == ["Azorius Control"] * len(ids)
    assert _stored(brew) == "Local Brew"


def test_settings_backfill_worker_migrates_an_old_schema(monkeypatch):
    # Codex round 3: the Settings worker calls scrapers directly, so a pre-#73 DB
    # wrote the event and then failed every deck (no source_archetype column).
    import sys, types
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])  # noqa: F841
    from scrapers import mtgtop8
    from gui.tabs.settings import _BackfillWorker
    init_db()
    c = get_connection()
    c.execute("ALTER TABLE decks DROP COLUMN source_archetype")   # pre-#73 schema
    c.commit()
    c.close()
    ev_row = {"source_id": "e9", "name": "Event", "date": "2026-10-01", "url": "u"}
    dk = {"source_id": "w1", "player": "p", "archetype": "Merfolks", "placement": 1, "url": "du"}
    monkeypatch.setattr(mtgtop8, "scrape_format_events", lambda *a, **k: [ev_row])
    monkeypatch.setattr(mtgtop8, "scrape_event_decks", lambda *a, **k: [dict(dk)])
    monkeypatch.setattr(mtgtop8, "scrape_deck_cards", lambda *a, **k: ({"Island": 60}, {}))
    monkeypatch.setattr(A, "apply_normalization", lambda **kw: None)
    worker = _BackfillWorker(["modern"], ["mtgtop8_latest"], pages=1)
    done = []
    worker.finished_ok.connect(done.append)
    worker.run()
    assert done == ["Done! Scraped 1 format/source combinations."]
    c = get_connection()
    assert c.execute("SELECT archetype, source_archetype FROM decks").fetchall()[0][:] == \
        ("Merfolk", "Merfolks")
    c.close()
