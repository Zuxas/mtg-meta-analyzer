"""One-off cleanup: only the approved rows change, and a backup is made first."""
import sqlite3

from analysis.archetypes import normalize
from scripts import owner_cleanup_20261230 as O


def test_every_spelling_is_one_deck():
    for s in ("4 Color Control", "4-Color Control", "4C Control", "4color control", "Four-Color Control"):
        assert normalize(s) == "Four-Color Control", s


def test_cleanup(tmp_path, capsys):
    db = tmp_path / "t.db"
    c = sqlite3.connect(db)
    c.executescript("""CREATE TABLE events (id INTEGER, name TEXT, source TEXT, event_type TEXT);
        CREATE TABLE decks (id INTEGER, archetype TEXT);
        CREATE TABLE matches (player1_arch TEXT, player2_arch TEXT, winner_arch TEXT);
        CREATE TABLE predictions (id INTEGER, target_week TEXT, correct INTEGER);
        INSERT INTO events VALUES (1,'League Cologne','mtgtop8','mtgo_league'),(2,'MTGO League','mtgtop8','mtgo_league'),
            (3,'MTGO Last Chance','mtgtop8','paper'),(4,'Big RCQ','spicerack','rcq'),(5,'MTGO Last Chance','mtgtop8',NULL);
        INSERT INTO decks VALUES (1,'4-Color Control'),(2,'Dimir Midrange');
        INSERT INTO matches VALUES ('4-Color Control','X','4-Color Control');
        INSERT INTO predictions VALUES (1,'2026-08-24',0),(2,'2026-08-24',NULL),(3,'2026-12-28',NULL),(4,'2026-12-21',1);""")
    c.commit(); c.close()

    def state():
        k = sqlite3.connect(db)
        return (k.execute("SELECT id, event_type FROM events ORDER BY id").fetchall(),
                [r[0] for r in k.execute("SELECT archetype FROM decks ORDER BY id")],
                k.execute("SELECT * FROM matches").fetchall(), [r[0] for r in k.execute("SELECT id FROM predictions ORDER BY id")])
    before = state()
    O.main(["--db", str(db)])
    assert state() == before and not list(tmp_path.glob("*pre_cleanup*"))        # dry run writes nothing
    O.main(["--db", str(db), "--commit"])
    ev, decks, matches, preds = state()
    assert ev == [(1, "paper"), (2, "mtgo_league"), (3, "mtgo_other"), (4, "rcq"), (5, None)]
    assert decks == ["Four-Color Control", "Dimir Midrange"] and matches == [("Four-Color Control", "X", "Four-Color Control")]
    assert preds == [2, 3, 4] and len(list(tmp_path.glob("*pre_cleanup*"))) == 1
