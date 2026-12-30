# Standard: decks / matches label gap (measurement only)

Run: `python -m analysis.label_crosswalk --format standard --since 2026-08-11` on 2026-12-30.
Read-only. No pairs were added to `CROSSWALK`.

| | |
|---|---|
| Labels in decks | 191 |
| Labels in matches | 369 |
| Shared | 96 |
| Deck appearances whose label also exists in matches | 96.7% |
| Match seats whose label also exists in decks | 71.2% |

## What it means

The decklist side is fine: nearly every Standard decklist carries a label the match
table also uses. The gap is on the match side, where seats carry generic labels that
no decklist uses: Dimir Deceit (265 seats), Jeskai (261), Izzet Elementals (246),
Jund (245), Mono Green (234), Jund Combo (180), Mono Green Combo (155), Boros (147),
Azorius (123), Four-Color (117). A colour pair such as "Jeskai" or "Boros" cannot be
mapped to one archetype, so no crosswalk pair is proposed for them.

Small decks-only labels that look like spelling variants (for the owner to decide,
as aliases rather than crosswalk pairs): "Azorious Momo" (2), "U/W Control" (2),
"4C Ctrl" (1), "4C Color" (3).

## Why Best Deck has no Standard matchups

Not labels. Matchup pairs with 10 or more recorded matches:

| Window | Pairs |
|---|---|
| last 8 weeks | 6 |
| last 16 weeks | 164 |
| last 30 weeks | 176 |

Correction (same day): Standard match results do not stop -- the newest recorded match
is 2026-12-26. Recent results are thin (the table above), and most recorded matches
predate the August ban. Deepening them is match-scraper work.
