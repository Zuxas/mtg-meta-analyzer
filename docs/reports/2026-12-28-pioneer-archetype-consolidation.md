# Pioneer archetype consolidation proposal (#95)

**Date:** 2026-12-28
**Status:** PROPOSED — Tom-gated (significant change to shared `analysis/archetypes.py`)
**Author:** Claude, for review with Tom before implementation

## Problem

33,966 Pioneer decks resolve to **661 distinct archetype strings**; 115 have n>=15.
The existing `ALIASES` block has only a handful of Pioneer entries (Greasefang
esper/orzhov->Abzan, Sacrifice rakdos/golgari->Jund, Creativity variants->Izzet
Creativity). Those don't cover the actual high-volume fragment strings in the
live data, so the Pioneer meta share is split across near-duplicates and the
Dashboard/field-optimizer under-count real pillars.

`normalize()` applies aliases at **read time** (like the label crosswalk), so
adding entries changes meta standings without a DB migration. A later
`--apply` pass (hot zone, needs the owner sign-off) would also rewrite stored
`decks.archetype`, but is NOT required for the share math to improve.

## A. Mechanical / high-confidence (propose: just add)

| fragment (lowercased key) | -> canonical | reason |
|---|---|---|
| `enigmatic incarnatio...` | `Enigmatic Incarnation` | truncation bug (n=30) |
| `lotus field combo` | `Lotus Combo` | same deck (n=70) |
| `amalia combo` | `Amalia Life` | same deck (n=56) |
| `izzet phoenix` | `Arclight Phoenix` | same deck (n=484) |
| `izzet arclight` | `Arclight Phoenix` | same deck (n=90) |
| `jund biotech sacrifice` | `Jund Sacrifice` | biotech is a subtheme (n=43) |
| `the rock (golgari control)` | `The Rock` | parenthetical dup (n=34) |

## B. Judgment calls (need Tom's ruling — color identity matters in Pioneer)

1. **`Greasefang Parhelion` (n=1086)** — color-agnostic combo name. Existing
   config makes **Abzan** canonical. Fold the big generic bucket into Abzan
   Greasefang, or keep "Greasefang" as its own color-agnostic canonical and
   point Abzan/Mardu/Esper/Orzhov at it? (Mardu Greasefang n=214 is currently
   unmapped and is a genuinely distinct build.)
2. **`Creativity` (n=333) vs `Izzet Creativity` (n=28)** — canonical is
   currently "Izzet Creativity" but the plain label is 12x more common.
   Flip canonical to "Creativity", or align plain->Izzet? Count says flip.
3. **`The Rock` (539) vs `Golgari Midrange` (402)** — same deck in most eras.
   Merge, and which way? (I lean Golgari Midrange as canonical — clearer.)
4. **`5 Color Niv-Mizzet` (125) / `Niv To Light` (39) -> `Niv-Mizzet Reborn`?**
   — Niv-to-Light is arguably a distinct ramp build.
5. **`Grixis Arclight` (24) -> `Arclight Phoenix`?** — Grixis Phoenix is a real
   splash variant; merge or keep?
6. **`Waste Not` (49) -> `Mono Black Waste Not` (198)?** and does
   `Bloodletter Slasher Black Control` (81) belong with it?
7. **Plain `Jund` (55) -> `Jund Sacrifice`?** — risky; "Jund" is ambiguous.

## Validation plan (after agreement)

- Add agreed keys to `ALIASES`, re-run `python -m analysis.query meta --format pioneer`
  before/after, confirm the consolidated pillars' shares rise and the distinct
  count drops without any single merge looking wrong.
- Unit test: extend `tests/` archetype-normalization coverage with the new keys.
- `--apply` DB migration deferred to a separate the owner-signed-off step (hot zone).
