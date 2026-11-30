# Standard label crosswalk: candidates (2026-11-30)

A proposal for review, not a change. Nothing here is applied. Measured on a
scratch copy of the live database, Standard events since 2026-06-01, labels
after `canonical_label()`.

## The gap

| | Covered | Of |
|---|---|---|
| Deck appearances whose label exists in `matches` | 85.6% | 5,232 |
| Match seats whose label exists in `decks` | 71.8% | 21,716 |

Largest labels on one side only:

- `decks` only: Superior Doomsday 160, Izzet Lesson 138, Superior Reanimator 65, Jeskai Tablet 63, Orzhov Amalia 58, Omniscience Combo 30.
- `matches` only: Orzhov Life Gain 360, Dimir Deceit 265, Jeskai 261, Jund 245, Jund Combo 189, 5C Landfall 163, Mono Green Combo 155, Boros 147, Four-Color 145, Azorius 123, Izzet Tempo 108, Orzhov 106, Grixis Reanimator 99, Temur Omniscience 94.

## Evidence: the same player on the same day

Where a player has exactly one deck label in `decks` for a date and also has
match rows that day, the two labels name the same list. 289 such player-days
exist; **only 86 carry the same label on both sides.**

| Players | `decks` label | `matches` label | Share of that `matches` label |
|---|---|---|---|
| 27 | Dimir Aggro | Dimir Midrange | 84% |
| 10 | Mono Green Landfall | 5C Landfall | 83% |
| 8 | Dimir Midrange | Dimir Deceit | 100% |
| 7 | Superior Doomsday | Dimir Excruciator | 70% |
| 7 | Jund Sacrifice | Jund | 100% |
| 6 | Izzet Spellementals | Izzet Elementals | 100% |
| 6 | Mono Green Aggro | Mono Green Landfall | 40% |
| 5 | Orzhov Amalia | Orzhov Life Gain | 83% |
| 4 | Mardu Aggro | Mardu Discard | 100% |
| 4 | Izzet Prowess | U-B-R-G Fling | 100% |

## What I would propose, and what I would not

Reasonable to approve (one-to-one, high share, names agree on colours):

1. Superior Doomsday = Dimir Excruciator
2. Orzhov Amalia = Orzhov Life Gain
3. Izzet Spellementals = Izzet Elementals
4. Mono Green Landfall = 5C Landfall (needs a look: "5C" for a mono-green list reads like a mislabel on the results side)

Needs your judgment, because the two sources disagree on which deck is which:

5. `decks` "Dimir Aggro" is `matches` "Dimir Midrange" (27 of 32), while `decks` "Dimir Midrange" is `matches` "Dimir Deceit" (8 of 8). A plain pair would merge three names that the sources use for two decks. This is the most-played Standard deck, so it matters most and is the easiest to get wrong.
6. Mono Green Aggro / Mono Green Landfall cross both ways (6 and 4).

Not proposed: colour-only names on the results side (Jeskai, Jund, Boros, Azorius, Orzhov, Four-Color). They are several decks each; a pair would be a guess.

Small numbers throughout: 289 player-days is about 1% of the match seats.
Pioneer has 16 matched player-days, too few to propose anything.

## How to reproduce

Join `decks` (player, normalized event date) to `matches` (player, normalized
date) in one format, keep players with a single deck label that day, count
label pairs. Read-only.
