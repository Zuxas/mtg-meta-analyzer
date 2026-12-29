# Pioneer Greasefang color variants (#95 phase 2)

**Date:** 2026-12-28
**Status:** SHIPPED (code: alias removal + test; data: live-DB relabel, backed up)
**Author:** Claude, implementing Tom's phase-2 ruling

## What Tom ruled (phase 1 review)
Do **not** blanket-fold `Greasefang Parhelion` (n=1086, color-agnostic) into
Abzan — Orzhov and Mardu are genuinely distinct builds. Resolve the decks by
mainboard where possible; reopen the existing esper/orzhov->Abzan aliases.

## What a mainboard color scan found
Classified all 1086 by the union color-identity of their nonland mainboard
cards (`deck_cards -> cards -> card_data.color_identity`; 0 cards missing data):

| color core | variant | decks |
|---|---|---|
| WB | Orzhov Greasefang | 561 |
| WBG | Abzan Greasefang | 473 |
| WUB | Esper Greasefang | 32 |
| WBR | Mardu Greasefang | 5 |
| 4+ color (identity bleed) | left as `Greasefang Parhelion` | 15 |

The majority (52%) are **Orzhov**, not Abzan — a blanket Abzan fold would have
mislabeled most of them. Tom's rejection was correct.

## Changes
1. **Removed** the `esper greasefang -> Abzan` and `orzhov greasefang -> Abzan`
   aliases in `analysis/archetypes.py` (they would have re-merged the variants
   at read time). `normalize()` now preserves each color variant.
2. **Relabeled** the 1071 cleanly-colored decks to their variant (live DB,
   backed up to `mtg_meta.db.bak-20261228-233724`). Durable: #73's upsert keeps
   the curated label on re-scrape. The 15 ambiguous 4+color decks were left as
   `Greasefang Parhelion` rather than guessed.

## Result (Pioneer, by canonical label)
Abzan 1458 · **Orzhov 561 (now visible, previously hidden in Abzan)** · Mardu
219 · Esper 32 · Greasefang Parhelion 15. Correct disaggregation — these are
distinct decks for matchup analysis.

## Verified
`tests/test_greasefang_variants.py` (5: each variant not folded) + 83 existing
archetype tests green.

## Deferred (owner's call)
- **New generic decks:** future first-seen Greasefang decks still arrive labeled
  `Greasefang Parhelion`. A periodic color-resolution pass (same classifier) in
  the scrape pipeline would keep them resolved -- a pipeline/hot-zone change,
  own spec.
- **Family rollup:** an optional "Greasefang" aggregate over the variants for a
  combined meta-share view (Tom's family concept). Needs a UI-consumer decision
  (Dashboard toggle / `get_meta_standings` rollup param). Not built; the correct
  baseline is the distinct variants.
- **Other cardlist audits** from phase 1 (Grixis Arclight, Bloodletter Slasher,
  generic Jund / Jund Biotech) use the same mainboard-scan technique when
  wanted.
