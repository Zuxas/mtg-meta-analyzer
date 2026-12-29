# KNN recovery of empty archetype labels: abandoned; stored labels are partly wrong

2026-12-29. Live DB `E:\mtg-data\mtg_meta.db`. No KNN label was written.

## What was tried

3,457 Standard decks are stored with an empty archetype (3,317 from MTGTop8).
The plan was to label them with the KNN classifier (mean ModernBERT card
embedding, k=5, cosine).

1. Downloaded `data/mtg_embeddings.parquet` (90 MB); `card_embeddings.is_available()` is now true.
2. The April model agreed with current labels on 32% of 199 recent labeled decks at 5/5 confidence. It was trained on raw labels eight months ago.
3. Retrained on canonical, non-placeholder labels. Held-out (15% split, 42,133 Standard decks, 178 classes):

| threshold | coverage | accuracy |
|---|---|---|
| >= 0.6 (3/5) | 97.4% | 89.8% |
| >= 0.8 (4/5) | 88.4% | 93.2% |
| >= 0.9 (5/5) | 75.5% | 96.6% |

4. Dry run on the unlabeled decks: 1,667 of 3,482 reached 5/5.

## Why it was not applied

A spot check of 14 of those 1,667 (seed 3) had about half wrong:

| voted | cards in the deck | reads as (from the cards) |
|---|---|---|
| Gruul Aggro | Cori-Steel Cutter, Drake Hatcher, Opt, Stormchaser's Talent | Izzet Prowess |
| Mono White Aggro | Caretaker's Talent, Lightning Helix, Sunfall, Urabrask's Forge | Boros control |
| Izzet Cauldron | Abhorrent Oculus, Helping Hand, Spyglass Siren | Azorius Oculus |
| Dimir Aggro | Sunfall, Wedding Announcement, Go for the Throat | Orzhov midrange |
| Selesnya Enchantments | Spyglass Siren, Subterranean Schooner, Gingerbrute | blue artifact aggro |

The held-out number does not transfer, for two reasons:

- Held-out decks have near-copies in the training set. Decks the source left unlabeled mostly do not.
- The training labels are themselves wrong in clusters, so five wrong neighbours agree.

## The larger finding: stored labels contradict the source

Standard, live DB:

| stored label | decks | of which contain | count |
|---|---|---|---|
| Gruul Aggro | 1,371 | Cori-Steel Cutter | 469 |
| Selesnya Enchantments | 243 | Spyglass Siren | 224 |
| Izzet Cauldron | 843 | Abhorrent Oculus + Helping Hand | 320 |
| Mono White Aggro | 490 | Lightning Helix + Caretaker's Talent | 33 |

Re-reading four MTGTop8 event pages: decks 17845 and 19019, stored `Izzet Cauldron`,
are "Jeskai Eidetic Memory" at the source; deck 41326, stored `Selesnya Enchantments`,
is "Azorius Aggro". Deck 826435, stored empty, is "Azorius Fliers" on its event page.

So the source has a name for these decks and the DB holds either nothing or a
classifier's guess. Which code wrote the guesses is not established. Candidates:
the scraper's KNN fallback (wrote at 3/5), or an old `classify_unknown_decks --apply`.
None of the affected rows has `source_archetype` (the column arrived with #73;
only 483 of 38,804 Standard MTGTop8 decks had it).

## What changed

- Scrapers (`mtgtop8.py`, `mtgdecks.py`): KNN fallback removed. Signature-card classifier kept.
- `build_training_set`: canonical labels, placeholders skipped.
- `backfill_junk_labels`: exists, dry-run default, not called by anything.
- `settings.py`: shadowed duplicate `_MLWorker` class removed.
- `scripts/backfill_source_labels.py`: fills `decks.source_archetype` from MTGTop8 event pages. Running for all formats.

## Next

1. When a format's fill completes: `python -m scripts.backfill_source_labels --report --format <fmt>`.
2. Relabel from source: empties first, then disagreements, keeping deliberate splits (Greasefang colors, crosswalk pairs). Backup, dry run, apply, verify.
3. Retrain KNN on the corrected labels and repeat the spot check. Add a nearest-neighbour distance gate (or switch to card-overlap similarity) before it writes anything.
4. Everything downstream of labels (meta share, matchup matrix, predictions) should be re-read after step 2.
