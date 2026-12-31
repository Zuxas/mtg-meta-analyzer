"""How a deck finished, in words. MTGTop8 numbers the lists of an MTGO League 1 to 8, but a
League has no placings: every published list went 5-0."""


def is_league(event_name: str) -> bool:
    return "mtgo league" in (event_name or "").lower()


def ordinal(n) -> str:
    if not n:
        return ""
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th') }"


def finish_text(placement, event_name: str = "") -> str:
    """"5-0" for a League list, "#3" for a placing, "" when unknown."""
    if is_league(event_name):
        return "5-0"
    return f"#{placement}" if placement else ""
