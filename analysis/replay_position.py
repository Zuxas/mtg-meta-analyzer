"""Turn a recorded game into positions the simulator can play on from.

One position per turn start, in the plain-data format the sim reads (its
engine/position.py): seat "a" is you, seat "b" the opponent. The sim scores each
position by playing it out (its scripts/win_curve.py); the largest drop between two
positions is where the game got away.

What a replay does not record is filled in honestly or left out:
- your library is your decklist minus every card of yours the replay has shown;
- the opponent's hand and library are unknown: they are dealt from `opp_deck` minus the
  cards of theirs that have been seen, and the sim re-deals them on every playout;
- tapped state, counters and token sizes are not in the replay data, so permanents are
  untapped and a token the card database does not know is a 1/1 on the sim's side.
"""
from collections import Counter

from analysis.replay_events import replay_board_at


def _names(cards, names=None, unnamed=None) -> list:
    """Card names. A card the replay has only an Arena id for is looked up in `names`
    ({arena id: name}); one that still has no name is counted in `unnamed` and left out."""
    out = []
    for c in cards:
        name = c.get("name") or (names or {}).get(c.get("grpid")) or (names or {}).get(str(c.get("grpid")))
        if name:
            out.append(name)
        elif unnamed is not None:
            unnamed.append(c.get("grpid"))
    return out


def _minus(deck: list, seen: list) -> list:
    """Deck list with the seen cards taken out, copy for copy."""
    left = Counter(deck)
    left.subtract(Counter(seen))
    out = []
    for name in deck:
        if left[name] > 0:
            out.append(name)
            left[name] -= 1
    return out


def game_numbers(replay: dict) -> list:
    return sorted({e["game_num"] for e in replay.get("events") or [] if e.get("game_num") is not None})


def positions_from_replay(replay: dict, my_deck: list, opp_deck: list, game_num: int = None,
                          grpid_names: dict = None) -> list:
    """Positions at the start of each turn of one game (the first game by default).

    my_deck / opp_deck: card names, one entry per copy (the 60 each side started with; for
    the opponent, the best list you have for their archetype).
    grpid_names: {Arena card id: name} for cards the replay recorded without a name.
    Each position carries "unnamed": {"a": n, "b": n}, the permanents and graveyard or
    exile cards that could not be named and are therefore missing from it. A position
    missing lands is not worth scoring."""
    events = replay.get("events") or []
    games = game_numbers(replay)
    if not games:
        return []
    game_num = games[0] if game_num is None else game_num
    my_seat = replay.get("my_seat")

    starts = []                     # (turn_num, seq of its first event, active seat)
    life = {"you": 20, "opp": 20}
    life_at = {}
    last_turn = None
    for ev in events:
        if ev.get("game_num") != game_num:
            continue
        turn = ev.get("turn_num")
        if turn and turn != last_turn:
            if last_turn is not None and turn < last_turn:
                break               # the log walked back into an earlier copy of the game
            starts.append([turn, ev.get("seq", 0), None])
            life_at[turn] = dict(life)
            last_turn = turn
        if starts and starts[-1][2] is None and ev.get("active_seat") is not None:
            starts[-1][2] = ev["active_seat"]
        if ev.get("life_after"):
            for k in ("you", "opp"):
                if ev["life_after"].get(k) is not None:
                    life[k] = ev["life_after"][k]
    starts = [s for s in starts if s[2] is not None]
    if not starts:
        return []
    on_play = starts[0][2] == my_seat if starts[0][0] == 1 else None

    out = []
    for turn, seq, active in starts:
        board = replay_board_at(events, seq)
        you, opp = board["you"], board["opp"]
        lost = {"a": [], "b": []}
        z = {seat: {zone: _names(side[zone], grpid_names, lost[seat] if zone != "hand" else None)
                    for zone in ("hand", "battlefield", "graveyard", "exile")}
             for seat, side in (("a", you), ("b", opp))}
        mine_seen = z["a"]["hand"] + z["a"]["battlefield"] + z["a"]["graveyard"] + z["a"]["exile"]
        theirs_seen = z["b"]["battlefield"] + z["b"]["graveyard"] + z["b"]["exile"]
        unseen = _minus(opp_deck, theirs_seen)
        n_hand = min(opp.get("hand_count") or 0, len(unseen))
        me_first = (active == my_seat) == (turn % 2 == 1) if on_play is None else on_play

        def cards(names):
            return [{"name": n} for n in names]

        out.append({
            "turn": (turn + 1) // 2,
            "to_play": "a" if active == my_seat else "b",
            "on_play": bool(me_first),
            "arena_turn": turn,
            "unnamed": {"a": len(lost["a"]), "b": len(lost["b"])},
            "a": {"life": life_at[turn]["you"], "hand": cards(z["a"]["hand"]),
                  "library": cards(_minus(my_deck, mine_seen)),
                  "battlefield": cards(z["a"]["battlefield"]),
                  "graveyard": cards(z["a"]["graveyard"]), "exile": cards(z["a"]["exile"])},
            "b": {"life": life_at[turn]["opp"], "hand": cards(unseen[:n_hand]),
                  "library": cards(unseen[n_hand:]),
                  "battlefield": cards(z["b"]["battlefield"]),
                  "graveyard": cards(z["b"]["graveyard"]), "exile": cards(z["b"]["exile"])},
        })
    return out
