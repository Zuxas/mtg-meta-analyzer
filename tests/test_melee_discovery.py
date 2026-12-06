"""#18: a failed or empty TournamentSearch discovery must raise DiscoveryFailed
(so the run exits nonzero) instead of looking like 'no new events', and each
run logs how many events were filtered out by min_players.

Fixtures are synthetic (the repo is public) but mirror the TournamentSearch
response shape {recordsTotal, data:[rows]} the live endpoint returns.
"""
import json
import logging
import os

import pytest

import scrapers.mtgmelee_scraper as ms


def _row(tid, players, date="2026-11-01", name="RC Modern"):
    return {"id": tid, "name": name, "startDate": date,
            "enrolledPlayerCount": players, "formatString": "Modern"}


class _SearchSession:
    """Stubs TournamentSearch. `total` drives the recordsTotal probe (length=1);
    `page_rows` is served for data pages. Set probe_fail / page_fail to raise."""

    def __init__(self, total=0, page_rows=None, probe_fail=False, page_fail=False):
        self.total = total
        self.page_rows = page_rows or []
        self.probe_fail = probe_fail
        self.page_fail = page_fail

    def post(self, url, data=None, headers=None, timeout=None):
        is_probe = data.get("variables[length]") == "1"
        if is_probe:
            if self.probe_fail:
                raise RuntimeError("403 Cloudflare")
            return _Resp({"recordsTotal": self.total, "data": []})
        if self.page_fail:
            raise RuntimeError("503 Service Unavailable")
        return _Resp({"recordsTotal": self.total, "data": self.page_rows})


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr(ms.time, "sleep", lambda *_: None)


def _use(monkeypatch, sess):
    monkeypatch.setattr(ms, "_session", lambda: sess)


def test_probe_failure_raises(monkeypatch):
    _use(monkeypatch, _SearchSession(probe_fail=True))
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=1)


def test_records_total_zero_raises(monkeypatch):
    _use(monkeypatch, _SearchSession(total=0))
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=1)


def test_page_failure_raises(monkeypatch):
    _use(monkeypatch, _SearchSession(total=150, page_fail=True))
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=2)


def test_success_returns_qualifying_and_logs_filtered(monkeypatch, caplog):
    sess = _SearchSession(total=3, page_rows=[
        _row("1", 40), _row("2", 64), _row("3", 6),   # 6-player one is below min
    ])
    _use(monkeypatch, sess)
    with caplog.at_level(logging.INFO):
        out = ms.fetch_tournament_list("modern", min_players=32, pages=1)
    assert {t["id"] for t in out} == {"1", "2"}       # the 6-player event filtered
    assert any("(1 below min_players=32, filtered)" in r.message for r in caplog.records)


def test_main_exits_nonzero_on_discovery_failure(monkeypatch):
    _use(monkeypatch, _SearchSession(probe_fail=True))
    with pytest.raises(SystemExit) as exc:
        ms.main(["--format", "modern", "--pages", "1"])
    assert exc.value.code == 2


class _Scripted:
    """Probe answers come from `totals` (last one repeats); page answers come
    from `pages` in order -- each a payload dict or an Exception to raise."""

    def __init__(self, totals, pages):
        self.totals, self.pages = list(totals), list(pages)

    def post(self, url, data=None, headers=None, timeout=None):
        if data.get("variables[length]") == "1":
            t = self.totals.pop(0) if len(self.totals) > 1 else self.totals[0]
            if isinstance(t, Exception):
                raise t
            return _Resp({"recordsTotal": t, "data": []})
        p = self.pages.pop(0)
        if isinstance(p, Exception):
            raise p
        return _Resp(p)


@pytest.mark.parametrize("payload", [{"recordsTotal": 1}, {"recordsTotal": 1, "data": []},
                                     {"recordsTotal": 1, "data": None}, ["not", "a", "dict"]])
def test_unusable_or_empty_in_range_page_raises(monkeypatch, payload):
    _use(monkeypatch, _Scripted([1], [payload]))
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=1)


def test_unusable_page_makes_main_exit_nonzero(monkeypatch):
    _use(monkeypatch, _Scripted([1], [{"recordsTotal": 1}]))
    with pytest.raises(SystemExit) as exc:
        ms.main(["--format", "modern", "--pages", "1"])
    assert exc.value.code == 2


def test_empty_tail_page_is_ok_when_fresh_total_shrank(monkeypatch):
    # total 101 -> last page start=100; it comes back empty because an event
    # was removed (fresh total 100), so the walk moves on to page 0.
    # The re-check sees the moved total and re-reads the newest page (page 0) once.
    sess = _Scripted([101, 100, 100], [{"data": []}, {"data": [_row("7", 40)]},
                                        {"data": [_row("7", 40)]}])
    _use(monkeypatch, sess)
    out = ms.fetch_tournament_list("modern", pages=2)
    assert [t["id"] for t in out] == ["7"]


def test_failed_newest_page_after_total_moved_raises(monkeypatch):
    sess = _Scripted([1, 101], [{"data": [_row("1", 40)]}, RuntimeError("503")])
    _use(monkeypatch, sess)
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=1)


def test_recheck_total_zero_raises(monkeypatch):
    _use(monkeypatch, _Scripted([1, 0], [{"data": [_row("1", 40)]}]))
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=1)


def test_failed_recheck_probe_keeps_walk_data(monkeypatch):
    class _ProbeDiesLater(_Scripted):
        probes = 0

        def post(self, url, data=None, **kw):
            if data.get("variables[length]") == "1":
                self.probes += 1
                if self.probes > 1:
                    raise RuntimeError("timeout")
            return super().post(url, data=data, **kw)
    _use(monkeypatch, _ProbeDiesLater([1], [{"data": [_row("1", 40)]}]))
    assert [t["id"] for t in ms.fetch_tournament_list("modern", pages=1)] == ["1"]


def test_confirmed_shrink_survives_a_failed_recheck_probe(monkeypatch):
    # 101 -> empty tail page -> confirmed 100 -> re-check probe times out: the
    # confirmed total stands in and the newest page (page 0) is still recovered.
    sess = _Scripted([101, 100, RuntimeError("timeout")], [{"data": []}, {"data": [_row("9", 40)]}])
    _use(monkeypatch, sess)
    assert [t["id"] for t in ms.fetch_tournament_list("modern", pages=1)] == ["9"]


def test_confirmed_shrink_with_empty_recovery_page_raises(monkeypatch):
    sess = _Scripted([101, 100, RuntimeError("timeout")], [{"data": []}, {"data": []}])
    _use(monkeypatch, sess)
    with pytest.raises(ms.DiscoveryFailed):
        ms.fetch_tournament_list("modern", pages=1)


def test_empty_page_with_fresh_total_zero_raises(monkeypatch):
    _use(monkeypatch, _Scripted([1, 0, RuntimeError("timeout")], [{"data": []}]))
    with pytest.raises(SystemExit) as exc:
        ms.main(["--format", "modern", "--pages", "1"])
    assert exc.value.code == 2


def _no_count(tid):
    r = _row(tid, 0)
    del r["enrolledPlayerCount"]
    return r


@pytest.mark.parametrize("rows", [
    [{}], [None, "x"], [{"name": "no id"}],
    [dict(_row("5", 64), gameDescription=7)],          # id ok, unreadable gameDescription
    [_no_count("5")],                                  # Magic row, no player-count field
    [_row("5", None)], [_row("5", "lots")],            # unreadable player count
    [_row("", 40)], [_row("abc", 40)], [_row(True, 40)],   # unusable id
    [{"gameDescription": "Flesh and Blood"}],          # non-Magic label but no id
    [{"id": 5, "gameDescription": " "}],               # whitespace label = Magic row, no count
])
def test_wholly_malformed_rows_make_main_exit_nonzero(monkeypatch, rows):
    _use(monkeypatch, _Scripted([1], [{"data": rows}]))
    with pytest.raises(SystemExit) as exc:
        ms.main(["--format", "modern", "--pages", "1"])
    assert exc.value.code == 2


def test_non_magic_rows_are_still_an_intentional_exclusion(monkeypatch):
    fab = dict(_row("5", 64), gameDescription="Flesh and Blood")
    _use(monkeypatch, _Scripted([1], [{"data": [fab]}]))
    assert ms.fetch_tournament_list("modern", pages=1) == []


def test_blank_game_label_is_validated_as_magic(monkeypatch):
    row = dict(_row("5", 64), gameDescription="  ")
    _use(monkeypatch, _Scripted([1], [{"data": [row]}]))
    assert [t["id"] for t in ms.fetch_tournament_list("modern", pages=1)] == ["5"]


def test_mixed_page_keeps_good_rows_and_explicit_zero_count_is_valid(monkeypatch, caplog):
    rows = [_no_count("4"), _row("5", 40), _row("6", 0), _row(7, "64")]
    _use(monkeypatch, _Scripted([1], [{"data": rows}]))
    with caplog.at_level(logging.INFO):
        out = ms.fetch_tournament_list("modern", min_players=32, pages=1)
    assert [t["id"] for t in out] == ["7", "5"]
    assert any("(1 below min_players=32, filtered)" in r.message for r in caplog.records)


class _Recorder(_Scripted):
    """_Scripted that records the start offset of every page read."""

    def __init__(self, totals, pages):
        super().__init__(totals, pages)
        self.starts = []

    def post(self, url, data=None, **kw):
        if data.get("variables[length]") != "1":
            self.starts.append(int(data["variables[start]"]))
        return super().post(url, data=data, **kw)


def test_confirmed_shrink_then_rebound_refills_the_unread_page(monkeypatch):
    # pages=1, totals 101 -> (empty start=100) confirmed 100 -> re-check 101 (rebound):
    # start=100 was never read with rows, so it is re-read.
    sess = _Recorder([101, 100, 101], [{"data": []}, {"data": [_row("9", 40)]}])
    _use(monkeypatch, sess)
    assert [t["id"] for t in ms.fetch_tournament_list("modern", pages=1)] == ["9"]
    assert sess.starts == [100, 100]


def test_confirmed_shrink_then_rebound_with_empty_refill_raises(monkeypatch):
    _use(monkeypatch, _Recorder([101, 100, 101], [{"data": []}, {"data": []}]))
    with pytest.raises(SystemExit) as exc:
        ms.main(["--format", "modern", "--pages", "1"])
    assert exc.value.code == 2


def test_confirmed_shrink_fills_the_shifted_window(monkeypatch):
    # pages=2, totals 201 -> (empty start=200) confirmed 200 -> re-check 200.
    # Window under 200 is starts 100 and 0: 100 is re-read (newest, total moved)
    # and 0 -- never read -- is filled; its qualifying event is found.
    sess = _Recorder([201, 200, 200], [{"data": []}, {"data": [_row("6", 6)]},
                                       {"data": [_row("6", 6)]}, {"data": [_row("3", 40)]}])
    _use(monkeypatch, sess)
    assert [t["id"] for t in ms.fetch_tournament_list("modern", pages=2)] == ["3"]
    assert sess.starts == [200, 100, 100, 0]


def test_unchanged_total_does_no_recovery_reads(monkeypatch):
    sess = _Recorder([201], [{"data": [_row("1", 40)]}, {"data": [_row("2", 40)]}])
    _use(monkeypatch, sess)
    ms.fetch_tournament_list("modern", pages=2)
    assert sess.starts == [200, 100]


def test_all_rows_below_floor_is_success_and_counts_distinct(monkeypatch, caplog):
    # Same 6-player event on the walk and on the re-read newest page: counted once.
    sess = _Scripted([1, 2], [{"data": [_row("6", 6)]}, {"data": [_row("6", 6), _row("8", 5)]}])
    _use(monkeypatch, sess)
    with caplog.at_level(logging.INFO):
        out = ms.fetch_tournament_list("modern", min_players=32, pages=1)
    assert out == []
    assert any("(2 below min_players=32, filtered)" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# Fixture regression coverage from 9a22c9c (2026-10-01 match-gap fix), restored.
# Live evidence (captured 2026-10-01, read-only probes):
#   * TournamentSearch is deterministic, returns rows ascending by id and ignores
#     `ordering`, BUT serves offset (start // length) * length (length capped at
#     500). The old start = total - 100*(page+1) never saw the newest total % 100 rows.
#   * SCG 442749 is a registration shell with no pairings section; its play is in
#     FLIGHT A/B (462365 / 462366), which use the normal round-selector markup.
# Fixtures are sanitized (tournament metadata and round markup only; no player data).
# ---------------------------------------------------------------------------
FIX = os.path.join(os.path.dirname(__file__), "fixtures", "melee")


def _search_fixture():
    with open(os.path.join(FIX, "tournament_search_modern_2026-10-01.json"), encoding="utf-8") as f:
        d = json.load(f)
    first = d["first_position"]
    # positions before the captured tail: synthetic old (2023) rows with small ids
    old = [{"id": 1000 + i, "name": f"Old event {i}", "startDate": "2023-01-01T00:00:00Z",
            "enrolledPlayerCount": 40, "formatString": "Modern", "gameDescription": "Magic: The Gathering",
            "status": "Ended"} for i in range(first)]
    return old + d["rows"], d["recordsTotal"]


class SnappingServer:
    """Fake TournamentSearch with the live server's paging rule: offset = start // length * length,
    length capped at 500, rows ascending by id."""

    def __init__(self, rows, total=None, transform=None):
        self.rows = rows
        self.total = len(rows) if total is None else total
        self.transform = transform
        self.calls = []

    def post(self, url, data=None, timeout=None, **kw):
        start, length = int(data["variables[start]"]), min(500, int(data["variables[length]"]))
        self.calls.append((start, length))
        off = (start // length) * length
        page = self.rows[off:off + length]
        if self.transform:
            page = self.transform(off, page)
        return _Resp({"recordsTotal": self.total, "recordsFiltered": self.total, "data": page})

    def get(self, *a, **k):
        raise AssertionError("no GET expected")


def _discover(monkeypatch, server, pages=3, min_players=32):
    monkeypatch.setattr(ms, "_session", lambda: server)
    return ms.fetch_tournament_list("modern", min_players, pages)


def test_captured_search_discovers_the_september_19_20_events(monkeypatch):
    rows, total = _search_fixture()
    assert total == len(rows) == 1151
    found = _discover(monkeypatch, SnappingServer(rows))
    ids = [t["id"] for t in found]
    for tid in ("448946", "467590", "467594", "451148", "462365", "462366"):
        assert tid in ids, tid
    assert len(ids) == len(set(ids))                                     # deduplicated
    dates = [t["date"] for t in found]
    assert dates == sorted(dates, reverse=True) and dates[0] == "2026-09-20"   # newest first


def test_requests_are_page_aligned_and_bounded(monkeypatch):
    rows, _total = _search_fixture()
    server = SnappingServer(rows)
    _discover(monkeypatch, server, pages=3)
    page_calls = [c for c in server.calls if c[1] > 1]
    assert all(start % length == 0 for start, length in page_calls)     # the server would snap anything else
    assert len(server.calls) <= 3 + 2                                    # pages + probe + one re-check (stable total)


def test_the_old_unaligned_window_really_misses_them():
    """Documents the root cause against the fake server: start=1051 is served from 1000."""
    rows, _total = _search_fixture()
    page = SnappingServer(rows).post(None, data={"variables[start]": "1051", "variables[length]": "100"}).json()
    ids = {r["id"] for r in page["data"]}
    assert not ids & {448946, 467590, 467594}


def test_discovery_tolerates_reordered_overlapping_and_inconsistent_pages(monkeypatch):
    rows, total = _search_fixture()

    def chaos(off, page):
        page = list(reversed(page))                                      # reordered
        if off >= 100:
            page = page + rows[off - 3:off]                              # overlaps the previous page
        return page + page[:2]                                           # duplicates within a page
    server = SnappingServer(rows, total=total + 7, transform=chaos)      # recordsTotal disagrees with rows
    found = _discover(monkeypatch, server, pages=4)
    ids = [t["id"] for t in found]
    assert len(ids) == len(set(ids))
    assert {"448946", "467590", "467594"} <= set(ids)
    dates = [t["date"] for t in found]
    assert dates == sorted(dates, reverse=True)
    assert len(server.calls) <= 4 + 2


def test_pages_argument_and_cli_are_unchanged(monkeypatch):
    rows, _total = _search_fixture()
    server = SnappingServer(rows)
    monkeypatch.setattr(ms, "_session", lambda: server)
    one = ms.fetch_tournament_list("modern", 32, 1)                      # positional (format, min_players, pages)
    assert {"467590", "467594"} <= {t["id"] for t in one}
    seen = {}
    monkeypatch.setattr(ms, "scrape_and_store", lambda **kw: seen.update(kw))
    ms.main(["--format", "modern", "--pages", "3", "--dry-run"])
    assert seen == {"format_name": "modern", "pages": 3, "min_players": 32, "dry_run": True}


def test_min_players_filter_still_applies(monkeypatch):
    rows, _total = _search_fixture()
    found = _discover(monkeypatch, SnappingServer(rows), pages=1, min_players=40)
    assert found and all(t["player_count"] >= 40 for t in found)
    assert "448946" not in {t["id"] for t in found}                      # 34 players


def _html(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


def test_existing_markup_yields_started_pairing_rounds_only():
    rounds, reason = ms._parse_round_ids(_html("view_447684_standard_markup.html"))
    assert reason == "ok"
    assert [n for _r, n in rounds] == ["Round 1", "Round 2", "Round 3", "Round 4", "Round 5",
                                       "Quarterfinals", "Semifinals", "Finals"]
    assert len({r for r, _n in rounds}) == 8                             # standings duplicates excluded


def test_scg_flight_markup_yields_started_rounds_and_rejects_unstarted_ones():
    html = _html("view_462365_scg_flight_a.html")
    anchor = '<div class="round-selector-container" id="pairings-round-selector-container">'
    if anchor not in html:
        anchor = '<div id="pairings-round-selector-container" class="round-selector-container">'
    assert anchor in html
    unstarted = ('<button class="btn btn-gray round-selector" data-id="9999999" data-is-started="False" '
                 'data-name="Round 8">Round 8</button>')
    html = html.replace(anchor, anchor + unstarted, 1)                   # an unstarted round in the pairings
    rounds, reason = ms._parse_round_ids(html)
    assert reason == "ok" and len(rounds) == 10
    assert 9999999 not in {r for r, _n in rounds}
    assert rounds[-1][1] == "Finals" and all(isinstance(r, int) for r, _n in rounds)


def test_scg_registration_shell_reports_no_public_pairings():
    rounds, reason = ms._parse_round_ids(_html("view_442749_scg_registration_shell.html"))
    assert rounds == [] and reason == "no-pairings-section"
