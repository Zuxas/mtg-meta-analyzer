# GOAL

One line: **a virtual top-level pilot.** Real games of Magic, played well enough by the computer
that the win rates can be trusted for choosing and tuning a deck.

Work on the first unfinished item. No cosmetic work while an item above it is open.
Every session: read this file and `docs/PROGRESS.md` first; add a dated line to PROGRESS when an item moves.

## Done means (each line is a number that can be measured)

1. **Pilot plays its cards.** For every deck in the current test field, no main-deck card is played
   less than 50% of the times it is drawn (pilot audit: `scripts/forge_card_audit.py`).
   Cards that fail are fixed (pilot hint) or listed with the reason.
2. **Sim agrees with real results.** On matchups with 200+ recorded matches, the simulated game-one
   win rate is within 8 points of the recorded one, on average (calibration report in `docs/reports/`).
   Today: 19.5 points on four Modern pairs.
3. **Post-rotation Standard (2027-01-29).** Rotation-proof lists for the top 16 decks, a round robin
   between them, and the table visible in the app. New-set cards added as they are revealed.
4. **Pilot decisions visible.** For any simulated game the app can show the plays turn by turn, and
   per deck: mana left unused, attacks not made, cards held.
5. **Sideboarded games.** Best-of-three with the deck's sideboard plan, not game one only.

## Rules that do not change

- The live database, the scrapers and the game-log reader are not touched without the owner's yes.
- No new or more frequent requests to tournament sites.
- The owner's own simulator repo (mtg-sim) is edited only with the owner's yes.
- Forge results are "the deck as Forge's pilot plays it": say so wherever a number is shown.
