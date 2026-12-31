"""Builds ("variants") of one archetype, from the lists people registered.

An archetype name hides different maindecks, and one representative list is one
pilot's choices. This groups an archetype's recent lists into at most three
builds by a plain rule -- no clustering library:

  distance between two lists = number of maindeck card replacements
                             = half the sum of absolute count differences

  repeat: take the most central list left (lowest total distance to the others),
          put every list within `radius` replacements of it in one group.

Each build is represented by that central list, a deck someone actually
registered. Lists are never averaged into a deck nobody played.
(Design: ChatGPT check 12, 2026-12-30. Sideboards are not part of the distance.)
"""
from __future__ import annotations


def list_distance(a: dict, b: dict) -> float:
    """Card replacements between two {card: count} maindecks."""
    return sum(abs(a.get(c, 0) - b.get(c, 0)) for c in set(a) | set(b)) / 2


def group_variants(lists, radius: float = 5, min_lists: int = 5, min_share: float = 0.10,
                   max_variants: int = 3) -> dict:
    """lists = [{"id", "main": {card: count}, ...}]. Returns
    {"variants": [{"center": list, "members": [lists, center included], "share": 0-1}],
     "outside": share of lists in no variant shown, "total": number of lists}.
    A variant needs `min_lists` lists and `min_share` of ALL lists; at most
    `max_variants`, biggest first."""
    left = sorted(lists or [], key=lambda d: str(d["id"]))
    total = len(left)
    groups = []
    while left:
        dist = {}
        for i, x in enumerate(left):
            for j in range(i + 1, len(left)):
                dist[i, j] = dist[j, i] = list_distance(x["main"], left[j]["main"])
        # ponytail: O(n^2) per round on <= ~200 lists of ~25 cards; cache if lists grow
        centre = min(range(len(left)),
                     key=lambda i: (sum(dist.get((i, j), 0) for j in range(len(left))), str(left[i]["id"])))
        members = [left[centre]] + [x for j, x in enumerate(left)
                                    if j != centre and dist[centre, j] <= radius]
        groups.append({"center": left[centre], "members": members})
        taken = {id(m) for m in members}
        left = [x for x in left if id(x) not in taken]
    keep = [g for g in sorted(groups, key=lambda g: -len(g["members"]))
            if len(g["members"]) >= min_lists and len(g["members"]) >= min_share * total][:max_variants]
    for g in keep:
        g["share"] = len(g["members"]) / total
    return {"variants": keep, "total": total,
            "outside": (1 - sum(g["share"] for g in keep)) if total else 0.0}


def distinguishing_cards(members, others, top: int = 5, min_gap: float = 1.0) -> list:
    """[(card, average copies in this build, average copies in the other lists)] for
    the maindeck cards whose average differs most, biggest gap first; gaps under
    `min_gap` copies are not worth naming."""
    def avg(ls):
        out = {}
        for d in ls:
            for c, n in d["main"].items():
                out[c] = out.get(c, 0) + n
        return {c: n / len(ls) for c, n in out.items()} if ls else {}
    a, b = avg(members), avg(others)
    rows = [(c, a.get(c, 0.0), b.get(c, 0.0)) for c in set(a) | set(b)]
    rows = [r for r in rows if abs(r[1] - r[2]) >= min_gap]
    return sorted(rows, key=lambda r: (-abs(r[1] - r[2]), r[0]))[:top]


def build_names(lists, radius: float = 5) -> list:
    """What to call each current build of a deck, biggest first: the two maindeck cards it
    plays most above the other builds ("Mind Stone + Chalice"). [] when the lists form
    fewer than two builds -- then there is nothing to tell apart."""
    vs = group_variants(lists, radius=radius)["variants"]
    out = []
    for v in vs if len(vs) > 1 else []:
        others = [m for w in vs if w is not v for m in w["members"]]
        cards = [c for c, a, b in distinguishing_cards(v["members"], others, top=12) if a > b][:2]
        if cards:
            out.append(" + ".join(cards))
    return out


def archetype_lists(con, format_name: str, archetype: str, since, until=None) -> list:
    """Every list of `archetype` dated `since` (a date) or later (and up to `until`),
    with its cards:
    [{"id", "player", "placement", "event", "event_date", "url", "online",
      "main": {card: n}, "side": [[n, card]]}]. Same stored-name and date handling as the gauntlet."""
    from analysis.gauntlet import SQL_NORM_DATE, stored_names
    d = SQL_NORM_DATE.format(col="e.date")
    stored = sorted(stored_names(con, format_name).get(archetype.casefold(), []))
    if not stored:
        return []
    marks = ",".join("?" * len(stored))
    rows = con.execute(
        f"SELECT d.id, d.player, d.placement, e.name, {d} AS dt, "
        f"(COALESCE(e.event_type, '') LIKE 'mtgo%' OR lower(e.name) LIKE '%mtgo%' "
        f" OR lower(e.name) LIKE '%magic online%') AS online, COALESCE(d.url, e.url) "
        f"FROM decks d JOIN events e ON e.id = d.event_id "
        f"WHERE lower(e.format) = ? AND d.archetype IN ({marks}) AND {d} >= ? AND {d} <= ?",
        [format_name.lower(), *stored, since.isoformat(),
         until.isoformat() if until else "9999-12-31"]).fetchall()
    out = {r[0]: {"id": r[0], "player": r[1], "placement": r[2], "event": r[3], "event_date": r[4],
                  "online": bool(r[5]), "url": r[6], "main": {}, "side": []} for r in rows}
    ids = list(out)
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        for deck_id, q, name, sb in con.execute(
                "SELECT c.deck_id, c.quantity, k.name, c.is_sideboard FROM deck_cards c "
                "JOIN cards k ON k.id = c.card_id WHERE c.deck_id IN (%s) "
                "ORDER BY c.quantity DESC, k.name" % ",".join("?" * len(chunk)), chunk):
            if sb:
                out[deck_id]["side"].append([q, name])
            else:
                out[deck_id]["main"][name] = out[deck_id]["main"].get(name, 0) + q
    return list(out.values())


def complete(lists, min_main: int = 40) -> list:
    """The lists with a whole maindeck stored; a partial list would look like a
    different build."""
    return [x for x in lists if sum(x["main"].values()) >= min_main]
