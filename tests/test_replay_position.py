"""A recorded game becomes one position per turn start, in the simulator's format."""
from analysis.replay_position import _minus, game_numbers, positions_from_replay


def _ev(seq, turn, active=None, diff=(), life=None, game=1):
    return {"seq": seq, "game_num": game, "turn_num": turn, "active_seat": active,
            "board_diff": [dict(d) for d in diff], "life_after": life}


def _put(iid, card, controller, to, known=True):
    return {"instance_id": iid, "card": card, "controller": controller, "to": to,
            "grpid": iid if known else None, "known": known}


REPLAY = {
    "my_seat": 2,
    "events": [
        # opening hands: two known cards for you, two hidden for the opponent
        _ev(1, 0, diff=[_put(1, "Island", "you", "hand"), _put(2, "Opt", "you", "hand"),
                        _put(50, None, "opp", "hand", known=False), _put(51, None, "opp", "hand", known=False)]),
        _ev(2, 1, active=1),                                               # opponent is on the play
        _ev(3, 1, active=1, diff=[_put(50, "Mountain", "opp", "battlefield")]),
        _ev(4, 2, active=2),
        _ev(5, 2, active=2, diff=[_put(1, "Island", "you", "battlefield"), _put(3, "Shock", "you", "hand")]),
        _ev(6, 2, active=2, diff=[_put(2, "Opt", "you", "graveyard")], life={"you": 20, "opp": 18}),
        _ev(7, 3, active=1),
        _ev(8, 3, active=1, diff=[_put(52, "Goblin Guide", "opp", "battlefield")], life={"you": 17, "opp": 18}),
        _ev(9, 4, active=2),
    ],
}
MY_DECK = ["Island"] * 3 + ["Opt"] * 2 + ["Shock"]
OPP_DECK = ["Mountain"] * 3 + ["Goblin Guide"] * 2 + ["Lightning Bolt"]


def test_minus_takes_out_copy_for_copy():
    assert _minus(["A", "A", "B"], ["A", "C"]) == ["A", "B"]


def test_one_position_per_turn_start():
    pos = positions_from_replay(REPLAY, MY_DECK, OPP_DECK)
    assert [(p["arena_turn"], p["turn"], p["to_play"]) for p in pos] == [
        (1, 1, "b"), (2, 1, "a"), (3, 2, "b"), (4, 2, "a")]
    assert all(p["on_play"] is False for p in pos), "the opponent took turn 1"


def test_zones_and_life_at_the_start_of_turn_three():
    p = positions_from_replay(REPLAY, MY_DECK, OPP_DECK)[2]
    names = lambda seat, zone: [c["name"] for c in p[seat][zone]]
    assert names("a", "hand") == ["Shock"]
    assert names("a", "battlefield") == ["Island"]
    assert names("a", "graveyard") == ["Opt"]
    assert sorted(names("a", "library")) == ["Island", "Island", "Opt"], "the list minus what was seen"
    assert names("b", "battlefield") == ["Mountain"]
    # one hidden card in the opponent's hand, dealt from their list minus the Mountain seen
    assert len(names("b", "hand")) == 1
    assert sorted(names("b", "hand") + names("b", "library")) == sorted(
        ["Mountain", "Mountain", "Goblin Guide", "Goblin Guide", "Lightning Bolt"])
    assert (p["a"]["life"], p["b"]["life"]) == (20, 18), "life as it stood when the turn began"


def test_later_turn_sees_later_life_and_board():
    p = positions_from_replay(REPLAY, MY_DECK, OPP_DECK)[3]
    assert (p["a"]["life"], p["b"]["life"]) == (17, 18)
    assert [c["name"] for c in p["b"]["battlefield"]] == ["Mountain", "Goblin Guide"]


def test_empty_and_other_games():
    assert positions_from_replay({"events": []}, [], []) == []
    two = {"my_seat": 2, "events": REPLAY["events"] + [_ev(20, 1, active=2, game=2), _ev(21, 2, active=1, game=2)]}
    assert game_numbers(two) == [1, 2]
    second = positions_from_replay(two, MY_DECK, OPP_DECK, game_num=2)
    assert [(p["arena_turn"], p["to_play"], p["on_play"]) for p in second] == [(1, "a", True), (2, "b", True)]


def test_a_card_with_only_an_arena_id_is_named_from_the_map_or_counted():
    replay = {"my_seat": 2, "events": [
        _ev(1, 1, active=1, diff=[{"instance_id": 9, "card": None, "grpid": 777, "controller": "opp",
                                   "to": "battlefield", "known": False}]),
        _ev(2, 2, active=2),
    ]}
    blind = positions_from_replay(replay, [], OPP_DECK)[1]
    assert blind["b"]["battlefield"] == [] and blind["unnamed"] == {"a": 0, "b": 1}
    named = positions_from_replay(replay, [], OPP_DECK, grpid_names={777: "Mountain"})[1]
    assert [c["name"] for c in named["b"]["battlefield"]] == ["Mountain"]
    assert named["unnamed"] == {"a": 0, "b": 0}
    assert len(named["b"]["hand"]) + len(named["b"]["library"]) == len(OPP_DECK) - 1, "the Mountain seen is not dealt again"


def test_cli_prints_the_curve_and_the_biggest_drop(monkeypatch, capsys, tmp_path):
    """The command line around it, with the simulator stubbed out."""
    import json
    from scripts import replay_win_curve as cli
    f = tmp_path / "r.json"
    f.write_text(json.dumps(REPLAY), encoding="utf-8")
    monkeypatch.setattr(cli, "sim_dir", lambda given=None: "SIM")
    monkeypatch.setattr(cli, "sim_deck", lambda sim, key: MY_DECK if key == "mine" else OPP_DECK)

    class _Done:
        returncode = 0
        stderr = ""
        stdout = json.dumps({"curve": [{"turn": 1, "to_play": "b", "win_rate": 0.5},
                                       {"turn": 1, "to_play": "a", "win_rate": 0.6},
                                       {"turn": 2, "to_play": "b", "win_rate": 0.2},
                                       {"turn": 2, "to_play": "a", "win_rate": 0.2}], "skipped": []})
    sent = {}

    def fake_run(cmd, **kw):
        sent["positions"] = json.load(open(cmd[2], encoding="utf-8"))
        sent["cmd"] = cmd
        return _Done()
    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    assert cli.main([str(f), "--me", "mine", "--opp", "theirs", "--playouts", "7"]) == 0
    out = capsys.readouterr().out
    assert len(sent["positions"]) == 4 and sent["cmd"][-1] == "7"
    assert "you win  60%" in out and "biggest drop: 40 points, going into turn 3" in out
    assert cli.main([str(f)]) == 2, "deck keys are required"
