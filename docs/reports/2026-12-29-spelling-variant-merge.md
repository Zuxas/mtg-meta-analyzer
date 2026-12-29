# Spelling-variant merge (186 aliases, 1,029 decks)

2026-12-29. Live DB. Backup `mtg_meta.db.bak-20261229-053551`.

## Finding

253 stored labels were another stored label's letters up to punctuation,
spacing or a trailing "s" (`Rubystorm` / `Ruby Storm`, `Eldrazi-Tron` /
`Eldrazi Tron`, `Izzet Lesson` / `Izzet Lessons`). Each split one deck's meta
share across two rows. The largest: 530 Standard decks under `Izzet Lesson`
against 1,117 under `Izzet Lessons`, so Izzet Lessons' Standard share was shown
about a third lower than it is.

## Rule

Same letters is not proof (a `Deaths Shadow` list in Modern scored 0.74 against
`Death's Shadow`, one deck of evidence). So each pair was also compared by cards:
mean mainboard card-count vector per (label, format), cosine between the two
spellings in every format where both appear.

- merge when min cosine >= 0.80 over shared formats;
- skip when there is no shared format, cosine is lower, or the label is not ASCII;
- minority spelling -> majority spelling.

Result: 186 merged, 67 left alone. `Izzet Lesson` -> `Izzet Lessons` scored 0.97
(Standard, 530 vs 1,117) and 0.81 (Pioneer, 3 vs 90). It had been pinned apart
as "borderline" in `tests/test_archetype_spelling_aliases.py` since September;
that pin is now reversed with the measurement in the test comment.

Left alone on purpose (cosine < 0.80): `Izzet Elemental` (0.71 vs `Izzet Elementals`),
`Dimir Ninja` (0.78 in Pioneer), `8+ Racks` (0.76), `Deaths Shadow` (0.74),
`Jeskai Wizard` (0.78 in Modern).

## Applied

`python -m analysis.archetypes --apply`: 186 mappings, 1,029 deck rows, 1,069
match rows. A second dry run reports nothing left to apply.

## Not done

- Non-ASCII variants (`Goryo\ufffdS Vengeance`, a zero-width-joiner `Esper Control`,
  `Golgari Gardens` with a dagger). These want a character clean-up in
  `pre_normalize`, not one alias each.
- `Mono U ...` / `Mono W ...` one-off names (dozens of singletons).
- Truncated names ending in `...` with no shared format.
- How the pairs were found is a one-off script; the method is above if it needs
  repeating: group by letters-only key, compare card vectors, gate at 0.80.
