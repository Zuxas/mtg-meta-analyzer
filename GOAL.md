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

## Where this is going (the owner's words, 2026-12-31)

The pilot is one thing with four uses. Build it once, in the order below; every item above
is a step toward it.

- **It plays any deck.** "Needs to be able to pick up any deck and play it" -- not a pilot written
  by hand per deck. The bar is a top-level competitor, not "it works".
- **The owner plays practice games against it.** "I want the top level competitor .. so I can play
  practice games against it eventually."
- **It reviews his replays.** "Go back through my replay and point out this is where you won or lost."
- **It coaches live.** "One day the app can watch me play and basically backseat gaming: here you're
  going to do X, target Y, draw cards with Z, attack with A and B, leave C to block, hold up this
  mana and that mana."

Build order:

1. **Fault finder.** After every turn of a simulated game (and of a stored replay): mana left with a
   castable card in hand, a land drop skipped, a card held many turns, a lethal attack not made,
   life paid for nothing. Run over every deck, not read by eye one game at a time.
2. **Engine foundation.** The engine lists every legal play from any position and copies a game
   cheaply. Needed by all four uses. The simplified card effects in the decks the owner plays are
   made exact as part of this.
3. **General pilot.** Chooses by trying the legal plays and playing forward. Measured deck by deck
   against the hand-written pilots and against recorded results until it beats them.
4. **Practice table.** The owner against the pilot, any two lists, with sideboards.
5. **Replay review.** Load a position from a stored replay, compare what was played with the
   alternatives, name the turn the game turned.
6. **Live coaching.** The same, from the live game log, in seconds. Last because it is hardest:
   the opponent's hand is hidden and has to be inferred.

Where the build order stands (2027-01-01, all in mtg-sim PR 263 unless said; the live list of
what is missing is mtg-sim `docs/PILOT-GAPS.md`):

- 1 Fault finder: built (`scripts/pilot_faults.py`, also against a real opponent), plus a second
  tool that found more: `scripts/pilot_ablate.py` swaps one of a pilot's own rules for the shared
  rule over the same games. 24 hand-written blocking, attack and mana rules lost and were removed.
- 2 Engine foundation: a game can be copied and played on from a turn start, from inside the main
  phase, from the attack and from the block. Not done: a full list of legal plays (targets and
  modes are still the card handlers' own choice) and exact effects for cards only a pilot resolves.
- 3 General pilot: first version. A pilot wrapped in search beats the same pilot without it
  (Zoo 55.3 vs 47.0, Energy 65.0 vs 59.0 over the same 300 games). The any-deck pilot (no deck
  knowledge, searches its plays) is close on simple decks (Rakdos 57.5 vs its script's 59.2) and
  lost on synergy decks (about 10% with Zoo, Affinity, Tron).
- 4 Practice table: first version, text only: mtg-sim `scripts/practice.py --me KEY --opp KEY
  --coach 12`. No sideboards, and the engine picks targets.
- 5 Replay review: first version, command line, in this repo: `scripts/replay_win_curve.py`
  (chance to win at each turn start of a recorded game, biggest drop). Only as right as the sim's
  pilots for the two decks; needs the Arena card-name table refreshed (owner decision).
- 6 Live coaching: the coach in the practice game is the seed (options scored before you choose).

Notes for whoever builds it:

- "Perfect" cannot be measured; "better than last round" can. Keep scoring against recorded
  results (`docs/reports/`) and against the hand-written pilots.
- Live advice during a tournament is outside assistance, and on Arena or MTGO ladder it may be
  against their terms. Check the current wording before it is used on a live account. Practice
  games and after-the-fact review have no such issue.
- The sim work lives in the owner's mtg-sim repo (PR 263 there, open). GitHub runs a card-text
  check with the local model on every push to it, on the owner's PC: push in batches.

## Rules that do not change

- The live database, the scrapers and the game-log reader are not touched without the owner's yes.
- No new or more frequent requests to tournament sites.
- The owner's own simulator repo (mtg-sim) is edited only with the owner's yes (given 2026-12-31:
  as pull requests, not merged without him).
- Forge results are "the deck as Forge's pilot plays it": say so wherever a number is shown.
