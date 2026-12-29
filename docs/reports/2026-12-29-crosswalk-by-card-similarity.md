# Label repair by card overlap, and crosswalk pairs by card similarity

2026-12-29. Live DB. Backups `mtg_meta.db.bak-20261229-055431` (before the first
repair pass) and `mtg_meta.db.bak-20261229-061540` (before the second).

## What was wrong

1. **Labels naming colors the deck does not play.** `scripts/audit_label_colors.py`
   before / after this work (share of color-named labels that fail):

| format / source | before | after |
|---|---|---|
| Standard / MTGTop8 | 16.9% (5,372) | 3.3% (1,073) |
| Pioneer / mtgdecks | 11.7% (663) | 0.2% (12) |
| Pioneer / MTGTop8 | 2.1% (379) | 0.2% (31) |
| Modern / MTGTop8 | 4.5% (1,161) | 1.8% (450) |
| Modern / mtgdecks | 3.9% (257) | 2.2% (144) |
| Legacy / MTGTop8 | 2.0% (189) | 1.2% (114) |
| Pauper / MTGTop8 | 6.0% (1,283) | 5.2% (1,109) |

2. **One deck under several names** (Modern above all). Meta standings showed
   `Boros Aggro` as Modern's fifth deck; it is Boros Energy under MTGTop8's name.

3. **Aliases that folded color variants together.** `"izzet murktide" -> "Dimir
   Murktide"` put 600 blue-red Modern lists under a black name; `rakdos sacrifice`
   and `golgari sacrifice` both became `Jund Sacrifice`; `rakdos reanimator` became
   `Dimir Reanimator`.

## What was built

- `analysis/card_knn.py` -- nearest labeled decks by tf-idf cosine over mainboard
  cards. A label comes back only on a 5/5 vote with mean similarity >= 0.8 that
  fits the deck's colors. Neighbours are *clean* decks only (labeled, colors fit),
  and votes are counted on the crosswalked name. Leave-one-out on 4,000 clean
  Standard decks (measured on the prototype, one color-rule revision earlier):
  97.0% at 74.8% coverage. A 26-deck spot check of proposed
  changes on dirty decks: 24 right or defensible (the embedding KNN it replaces
  for this job was about half wrong on the same kind of deck).
- `analysis.card_knn.plays` -- the color rule: 2+ non-land cards of every named
  color by color identity; for a `Mono X` label, fewer than 8 cards no named
  color can cast.
- `scripts/repair_labels.py` -- for decks that are unlabeled or fail the color
  rule: signature rule (Standard only) -> card vote -> recorded source label ->
  recolor (keep the noun, swap the color word; generic roles and nine named
  families only; 20+ decks making the same move). Dry run by default; every
  change goes to `data/label_repairs/<format>-<timestamp>.csv`.
- `config/archetypes/standard.txt` -- new `Azorius Oculus` rule (Abhorrent Oculus
  + Helping Hand, 3+ each). About 590 Standard decks play that shell and none had
  its name.

## What was applied

Two repair passes (the second after the crosswalk and alias changes below):

| format | pass 1 | pass 2 |
|---|---|---|
| Standard | 2,900 | 2,916 |
| Pioneer | 729 | 271 |
| Modern | 139 | 691 |
| Pauper | 101 | 81 |
| Legacy | 24 | 62 |

Largest moves: `Grixis Discard` -> `Izzet Cauldron` 890; `Abzan Greasefang` ->
`Orzhov Greasefang` 668 + 30; `Dimir Murktide` -> `Izzet Murktide` 591; `Gruul
Aggro` -> `Izzet Prowess` 448 (Cori-Steel Cutter lists); unlabeled -> `Azorius
Oculus` 220; `Jund Sacrifice` -> `Rakdos Sacrifice` 123 / `Golgari Sacrifice` 92.

Pass 1 also ran the signature-rule step on Legacy, Modern and Pauper without a
reviewed dry run. Those rule files match loosely (Modern blue-red Murktide ->
`Izzet Prowess`), so the 390 rule-made changes in those three formats were
reverted from the manifests the same hour and the step is now Standard-only
(`RULE_FORMATS`).

## Crosswalk additions (read-time, stored labels untouched)

Method: mean mainboard vector per label over clean decks; cosine between labels
in the same format; never across two different color names; target = the name
with the most match seats. Modern >= 0.96 (51 pairs), Standard >= 0.975 (11),
Pioneer >= 0.98 (6). Bare one-word names (`Zoo`, `Tron`, `Prowess`) left out.

Modern all-time standings, before -> after: Boros Energy 4,187 -> 7,956; Domain
Zoo (not in the top 12) -> 2,865; Izzet Prowess 2,053 -> 2,600; Goryo's
Vengeance 2,214 -> 2,505; Ruby Storm 1,833 -> 2,321. `Boros Aggro` no longer
appears as its own row.

`tests/test_conversion.py` Boros Energy reference re-pinned for the added seats.

## Aliases removed

27 cross-color aliases in nine families: Murktide, Reanimator, Sacrifice,
Creativity, Cauldron, Pixie, Spellementals, Birthing Ritual, Convoke. Affinity,
Bogles, Dredge, Elves and Neoform still fold (mostly-colorless decks, or one
shell with splashes).

## Limits

- What still fails the color rule is mostly honest: artifact decks named for two
  colors (Pauper/Modern Affinity), `Golgari / Jund Garden`. The rest (Standard
  `Esper Raffine`, `Selesnya Enchantments`, `Simic Jackal` on other colors) had no
  unanimous vote; the source-label fill is the next chance for them.
- A recolor trusts the noun. `Dimir Aggro` on black-green became `Golgari Aggro`
  (489) where a vote was not unanimous; some of those are midrange lists.
- A second pass votes partly on labels the first pass wrote. Two passes were run;
  the script is idempotent but repeated passes can spread a coarse source name.
- Decks whose label already fits their colors were never touched, so a wrong
  label with the right colors (27 Oculus lists stored as `Azorius Omniscience`)
  is still there.
- The crosswalk merges at read time in `get_meta_standings`,
  `get_real_matchup_winrates`, `rcq_equity`. Surfaces that read `decks.archetype`
  directly still show the separate names.
