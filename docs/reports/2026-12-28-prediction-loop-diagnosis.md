# Prediction loop diagnosis (the "looks-done-but-isn't" gap)

**Date:** 2026-12-28
**Status:** DIAGNOSIS — proposed fix touches a hot zone (`predictions` write path), needs owner sign-off before code.
**Author:** Claude

## TL;DR

There is **no open GitHub issue** for a "prediction loop" — the "#85" label in a
prior session summary was wrong (#85 is a merged startup-perf PR). The only
standing signal was a stale note: *"~10% hit rate, recheck Calibration once a
few scheduled weeks have been scored."* Measured today, the real state is
different and the headline number is **not trustworthy** because of a concrete
bug.

## What the loop does (`analysis/predictions.py`)

- `generate_predictions(format, weeks_back=4)` — logs, for `target_week` = next
  Monday: `top_meta` (top-5 most-played), `trending_up`/`trending_down` (ranks
  5-15 whose recent share moved >25% vs the prior-weeks average).
- `validate_predictions()` — once the target week has ended, scores each
  pending row against that week's standings (`top_meta` correct if actual rank
  <= predicted+2; trend correct if share moved the predicted way).
- `accuracy_report()` / Dashboard Predictions tab surface the hit rate.

The generation model and the scoring rules are reasonable. The loop's
*bookkeeping* is what's broken.

## Measured on the live DB (2026-12-28)

- **284 prediction rows, but only 173 distinct** `(format, archetype, type,
  target_week)` keys -> **111 rows (39%) are duplicates.**
- Cause: `generate_predictions` has **no idempotency guard**. The pipeline (or a
  manual run) generated the same target week multiple times and each run
  `INSERT`ed a fresh copy. Example: Standard `target_week=2026-03-23` was
  generated on 2026-03-20, 03-21 AND 03-22; several keys appear x5-x6.
- Effect: every accuracy metric double/triple-counts the weeks that were
  generated more than once. The reported hit rate (**29%** scored: top_meta
  16/80, trending_up 29/87, trending_down 17/47) is computed over inflated rows
  and is **not a valid measure of the model**.
- Secondary: archetype labels are **not canonicalized at generation** —
  `Monogreen Landfall` and `Mono-green Landfall` are logged as separate
  predictions for the same deck/week.
- Only **6 weeks have ever been scored** (Mar-Aug 2026), then a gap to now:
  consistent with the harness scheduler being disabled (#76/#77) and the
  scheduled checkout being stuck off `main` (#67). Validation weeks were NOT
  thin (195-924 appearances each) — data sparsity is not the problem.

## Proposed fix (phased; the first is the real bug)

1. **Idempotent generation (the fix).** Before logging a `target_week`, either
   (a) `DELETE FROM predictions WHERE format=? AND target_week=? AND correct IS
   NULL` (replace only the still-pending set), or (b) add a `UNIQUE(format,
   archetype, prediction_type, target_week)` index and `INSERT OR REPLACE`.
   Prefer (a): it never clobbers an already-scored row. Canonicalize
   `archetype` via `canonical_label()` at insert so label variants collapse.
   One-off cleanup of the existing 111 dup rows is a separate backed-up step.
2. **Re-measure.** Only after dedup is the hit rate meaningful. If it's still
   low, *then* revisit the model (e.g. trend thresholds, confidence-gating weak
   calls) — not before.
3. **Scoring cadence.** The Aug->Dec gap is the disabled scheduler, not a
   predictions.py bug; folded into the harness #76/#77 re-enable, not here.

## Hot-zone blast radius (for sign-off)

- **Zone:** `predictions` table write path in `mtg_meta.db` (a hot zone).
- **What changes:** `generate_predictions` gains a pre-insert delete (or a
  UNIQUE index + upsert) and canonicalizes the stored label. No other table.
- **If wrong:** worst case a `target_week`'s pending predictions are deleted and
  re-inserted (regenerable); option (a) explicitly excludes `correct IS NOT
  NULL` so **scored history is never touched**. The one-off dup cleanup is the
  only destructive step and would be backed-up + dry-run-first.
- **Reach:** Dashboard Predictions tab + `accuracy_report` numbers change (they
  become correct); nothing else reads this table.

## Recommendation

Approve fix #1 (idempotent + canonicalized generation) as a small, tested PR;
leave the dup-row cleanup as a backed-up one-off; defer any model change until
a few post-dedup weeks are scored. No model redesign is justified by the data
yet.
