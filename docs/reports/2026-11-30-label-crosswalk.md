# Label crosswalk: decks vs matches (2026-11-30)

Measured with `python -m analysis.label_crosswalk` on a scratch copy of the
live database, events since 2026-06-01, labels after `canonical_label()`.
Nothing was written. This is a proposal for review, not a change.

## The gap

| Format | Deck appearances whose label exists in `matches` | Match seats whose label exists in `decks` | Shared labels |
|---|---|---|---|
| Modern | 47.7% of 10,687 | 74.8% of 62,692 | 114 (375 vs 556) |
| Standard | 85.6% of 5,232 | 71.8% of 21,716 | 84 (216 vs 370) |
| Pioneer | 40.2% of 2,585 | 32.0% of 724 | 24 (136 vs 125) |

Field share comes from `decks` and win rates from `matches`, joined on the
exact label. In Modern, more than half of what the field is made of cannot be
looked up in the results.

## Why not just add aliases

`ALIASES` is format-blind. Several of the names below mean a different deck
in another format ("Instant Reanimator" in Legacy, "Urzatron" in Pauper,
"Yawgmoth" in Pioneer). The proposal is a **per-format** map applied where the
two tables are joined, leaving stored labels alone:

```python
CROSSWALK = {"modern": {"Instant Reanimator": "Goryo's Vengeance", ...}}
def field_label(label, fmt): return CROSSWALK.get(fmt, {}).get(label, label)
```

## Modern: proposed pairs

Appearances since 2026-06-01. D = `decks`, M = `matches` seats.

| Map these | To | Volume moved | Confidence |
|---|---|---|---|
| Instant Reanimator (D 573), Esper Goryo (D 18), W-U-B-G Goryo's (M 1,925), 4 Color Goryo's (M 81), 4 Colour Goryo's (M 61) | Goryo's Vengeance (M 1,910) | D 591, M 2,067 | High |
| Broodscale Bloodchief (D 1,142), Broodscale (D 14), Mono Green Broodscale (M 3,366), Mono Green Eldrazi Broodscale (M 851) | Broodscale Combo (M 1,798) | D 1,156, M 4,217 | High |
| Gruul Broodscale (M 718) | Broodscale Combo | M 718 | Medium: a colour variant, may be worth keeping apart |
| Izzet Cutter Prowess (D 585) | Izzet Prowess (M 5,680) | D 585 | High |
| Devoted Combo (D 238), Abzan Devoted Druid Combo (M 941) | Devoted Druid Combo (M 960) | D 238, M 941 | High |
| Boros Ponza (D 215), Boros Land Destruction (Kaheera) (M 770) | Boros Land Destruction (M 276) | D 215, M 770 | High |
| Mono Red Ruby Storm (M 519), Mono Red Storm (M 261) | Ruby Storm (D 339, M 750) | M 780 | High / Medium for the second |
| Mono Green Eldrazi Tron (M 284) | Eldrazi Tron (M 3,454) | M 284 | High |
| Urzatron (D 460) | Eldrazi Tron | D 460 | Medium: mtgtop8 files every Tron build here |
| Pinnacle Affinity (D 482), Cutter Affinity (D 46) | Izzet Affinity (M 3,310) | D 528 | Medium |
| Landless Belcher (D 157), Tameshi Belcher (M 268), Mono Blue Tameshi Belcher (M 44) | Mono Blue Belcher (M 255) | D 157, M 312 | Medium |
| Yawgmoth (D 90) | Golgari Yawgmoth (M 453) | D 90 | High |
| 5C Domain Aggro (D 97), 5 Color Domain Zoo (M 58), 5 Colour Domain Zoo (M 24) | Domain Zoo (M 1,741) | D 97, M 82 | High |
| Golgari Necrodominance (D 54) | Golgari Necro (M 297) | D 54 | High |
| Scepter Chant (D 322) | Azorius Chant (M 380) | D 322 | Medium |

If every row is accepted, Modern coverage goes from 47.7% to about 90% of
deck appearances and from 74.8% to about 91% of match seats. The High rows
alone give about 76% and 89%.

**Leave alone:** bare colour names in `matches` (Four-Color 425, Mono Green
348, Izzet 319, Boros 149, Rakdos 143, Esper 132, Dimir 98). They are players
who entered no deck name, not a deck.

## Standard and Pioneer

Standard's gap is mostly bare colour names and loose melee labels (Jeskai 261,
Jund 245, Boros 147, Orzhov Life Gain 360, Dimir Deceit 265); few clean pairs.
Candidates: Superior Doomsday (D 160) / Doomsday; Izzet Lesson (D 138) vs
Izzet Lessons; Omniscience Combo (D 30) / Temur Omniscience (M 94).

Pioneer has only 724 match seats since June (#18: melee has little Pioneer),
so a crosswalk would not buy much yet.

## What is needed from the owner

Mark each Modern row yes or no. I will then add the per-format map, apply it
at the join in `get_field_ev` / `rcq_equity` / the heatmap pool, and re-run
this report to show the coverage that results.
