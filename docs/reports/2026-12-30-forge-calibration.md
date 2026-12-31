# Forge vs recorded results, first calibration (2026-12-30)

Question: can Forge's AI-vs-AI games stand in for thin match data?
Answer today: **no**. The rules are right; the pilots are not close to people.

Newest tournament main decks, single games, no sideboards. "Recorded" is every melee match on
file, mostly from before the 2026-11-30 Modern ban, best of three with sideboards.

## Default AI against the stronger settings (Modern, 120 games per cell)

| Matchup (win % of the first deck) | Recorded (matches) | Default AI | `-a Hardest Hardest -mc on` |
|---|---|---|---|
| Boros Energy vs Izzet Prowess | 52.5 (1,168) | 78.3 | 54.2 |
| Boros Energy vs Eldrazi Tron | 54.3 (744) | 38.3 | 31.7 |
| Amulet Titan vs Boros Energy | 51.8 (1,284) | 13.3 | 14.2 |
| Boros Energy vs Izzet Affinity | 51.6 (1,091) | 87.5 | 67.5 |
| **Mean gap, points** | | **29.1** | **19.5** |

Each cell is good to about +-9 points at most. The gain comes from two pairs; Eldrazi Tron got worse by
less than the margin and Amulet Titan did not move. Four pairs is a small sample to pick a setting on.
Always guessing 50% would miss these four by 2.6 points, so Forge adds no information here. The stronger
setting is what the app uses; it takes about three times as long. `-mc max` was too slow to finish.

## Two mistakes caught before this was published

- A first comparison read "34 down to 17". It set a play / draw average for the default AI against plain
  rates for the others. Both columns above are plain rates from one run.
- The play / draw average itself is gone from the headline. The loser starts the next game, so in a
  one-sided matchup half of that average rests on 15-20 games (Titan on the draw: 0 of 16).

The first game of each process was also checked, after 1 win in 6 looked odd in one run. Over the 48 first
games of this test the first deck won 21, about 23 expected: no sign of an effect.

## Why the pilots miss

Forge's own card files mark 2,473 cards `AI:RemoveDeck:All`: its AI does not use them. A log audit
(`scripts/forge_card_audit.py`, 30 games, default AI) agrees: Mishra's Bauble, Goblin Bombardment,
Scapeshift and Summoner's Pact were played 0 times. Izzet Affinity carries 11 such cards, Amulet Titan 6,
Izzet Prowess 4, Boros Energy 3, Eldrazi Tron none. The app names these cards under every Forge result.

Amulet Titan also plays its key cards at a third to a half of the expected rate (Amulet of Vigor 36%,
Green Sun's Zenith 44%, default AI).

## Reproduce

    python -m scripts.forge_calibration run out.jsonl --pairs 12 --games 100
    python -m scripts.forge_calibration report out.jsonl
    python -m scripts.forge_card_audit modern "Izzet Prowess" "Boros Energy" -n 40

## Addendum 2026-12-31: un-flagging the ignored cards

On a copy of Forge, `AI:RemoveDeck:All` was removed from all 2,473 cards. The AI then plays them
(30-game audit, Boros Energy vs Izzet Affinity: Mishra's Bauble 109% of draws, Engineered Explosives 76%,
Claws of Gix 83%, Goblin Bombardment 39%; all 0 before). Same four pairs, same settings, 120 games each:

| Matchup (win % of the first deck) | Recorded | Unpatched | Cards un-flagged |
|---|---|---|---|
| Boros Energy vs Izzet Affinity | 51.6 | 67.5 | 70.0 |
| Boros Energy vs Izzet Prowess | 52.5 | 54.2 | 61.7 |
| Boros Energy vs Eldrazi Tron | 54.3 | 31.7 | 35.0 |
| Amulet Titan vs Boros Energy | 51.8 | 14.2 | 14.2 |
| **Mean gap, points** | | **19.5** | **21.1** |

Not adopted. Playing the cards is not the same as playing them well.
