# Standard: deck labels vs match labels (2026-12-29)

`python -m analysis.label_crosswalk --format standard --since 2026-06-01`, read-only.

## Reading

- 97.1% of deck appearances carry a label that also exists in the match results. The deck side is fine.
- 71.7% of match seats carry a label that exists in decks. The gap is on the match side, and its biggest
  labels are generic colour names (Jeskai 261, Jund 245, Mono Green 234, Boros 147, Four-Color 145,
  Azorius 123, Orzhov 106, Golgari 67). A colour pair is not one deck, so none of these can be mapped
  one-to-one; a crosswalk entry would be a guess.
- Named match-only labels that might be the same deck as a deck-side label, for the owner to confirm or
  reject (nothing added to `CROSSWALK`): Dimir Deceit (265), Izzet Elementals (250; decks side has
  Roaming Elementals 12, 4C / 5C Elementals), Jund Combo (189), 5C Landfall (163), Mono Green Combo (155),
  Izzet Tempo (108), Grixis Reanimator (99), Temur Omniscience (94), Temur Prowess (81), Izzet Fling (70).
- Deck-side spellings that look like alias-table misses, not crosswalk pairs: Azorious Momo (2) for
  Azorius Momo, Boros Dwarfs (2) for Boros Dwarves, 4-Color Control (5) for Four-Color Control.
- Eldrazi Tron (93 seats) in Standard match results is a Modern deck: those matches are filed under the
  wrong format at the source.

## Output

```
standard since 2026-06-01: 105 shared labels (213 in decks, 392 in matches)
  deck appearances whose label also exists in matches: 97.1%
  match seats whose label also exists in decks:        71.7%
  -- decks only
         13  White Weenie
         12  Roaming Elementals
         10  Naya Aggro
          5  4-Color Control
          5  Burn
          4  Allies
          4  Grixis Aggro
          3  Dimir Dark Matter
          3  Jeskai Black Control
          3  Jeskai Pinnacle Aggro
          3  Jeskai Superfriends
          3  Simic Rhythm
          2  4C Elementals
          2  4C Legends
          2  5C Elementals
          2  Abzan Control
          2  Azorious Momo
          2  Azorius Flash
          2  Boros Dwarfs
          2  Discover
          2  Esper Tempo
          2  Jeskai Black
          2  Landfall
          2  Mono B Aggro
          2  Naya Delirium
  -- matches only
        265  Dimir Deceit
        261  Jeskai
        250  Izzet Elementals
        245  Jund
        234  Mono Green
        189  Jund Combo
        163  5C Landfall
        155  Mono Green Combo
        147  Boros
        145  Four-Color
        123  Azorius
        108  Izzet Tempo
        106  Orzhov
         99  Grixis Reanimator
         94  Temur Omniscience
         93  Eldrazi Tron
         91  Mono Green Midrange
         89  U-B-R-G Combo
         81  Temur Prowess
         78  Jeskai Midrange
         78  Orzhov Combo
         74  Jeskai Tokens
         70  Izzet Fling
         70  Orzhov Midrange
         67  Golgari
```
