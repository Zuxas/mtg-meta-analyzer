# What's new

What changed in the app, newest first, in plain words. Open it from the **What's new** button in the header.

## 2026-12-31

**Dashboard**
- When a ban falls inside your timeframe, Win Rate and Popular count only decks played since the ban, and the title says so. Modern no longer mixes in the weeks when Broodscale was legal.

- The Dashboard chart and the Charts tab no longer draw decks a ban removed. Meta Shift compares the time since the ban with the same number of days before it.
- Matchup Data > Equilibrium works on short timeframes. It used to say there was not enough data.

**Prep Checklist and the printout**
- Standard rotation (January 29): My Decks and the Deck Analyzer now tell you how many cards of a Standard list will not be legal afterwards, and which ones.
- The deck window's Average Deck tab shows main deck and sideboard side by side, so the sideboard is visible without scrolling.
- Prep Checklist: the table of your decks no longer cuts its last row in half.
- Deck Analyzer: the list of similar tournament decks is readable (it was tiny), and a clean deck no longer shows a big empty problems table.
- Simulate: the Run button stands out and the other buttons match the rest of the app.
- Breaker Math is readable now: bigger text in the app's normal font instead of tiny typewriter text.
- Scout shows eight repeat pilots instead of five; in Guides the Save Bookmark button sits right under the form.
- Matchup Data: long deck names in the column headers show in full on two lines instead of being cut in the middle. Match Log: the table is wider so the last columns are on screen.
- Event Optimizer: Analyze Field and the other buttons stay on screen instead of scrolling away, and the empty grade dash is gone when there is no grade.
- My Decks > Match History shows a paper deck's matches straight away instead of "No matches in this filter". The matchup grid fills its pane, and the Match Log's matchup list is no longer cut off.
- My Decks: the decklist shows in three columns (spells, lands, sideboard) so the whole 75 fits on screen, and the buttons along the bottom match.
- Dashboard looks tidier: the top row of controls lines up, the three tables show more rows, and the chart is wider (its zoom and save buttons are behind "Chart tools").
- Saving a bookmark for a link you already had now tells you it replaced the old one.
- Replay viewer: events that used to say only "Zone" now say what moved where, Jump To shows which game each entry is in, and the list scrolls to the event you jump to.
- Replay viewer: mulligans and keeps are listed under "Before turn 1" instead of a wrong turn number, and two buttons that did nothing are gone.
- Deleting a bookmark now asks first, and a puzzle cannot be saved without a question and a solution.
- My Decks: editing a deck can no longer wipe its list by accident, importing a shared deck file refuses empty files and exact repeats, and Share works with any deck name.
- The orange text above the table is much shorter. Hover over it for the full details.
- The mirror match now has its own line above the table: how much of the field it is, whether you have a plan, and your record.
- The prep package printout warns when your list has a banned card, and marks sideboard plans that do not add up (5 cards in, 2 out).

**Which of my decks**
- Prep Checklist no longer puts a list with banned or rotated cards at the top. Those lists go to the bottom in red; hover to see the cards. More of your decks fit on screen.

**Editing a match**
- Fixed: pressing Edit and OK on a match changed the opponent's deck to the most played deck of the format. If you have edited matches before, check their opponents.
- Matches without a round (Arena ladder) can be edited, and swap notes on a new match are saved.
- A new match starts with no opponent filled in.

**Post-Event, Clusters and Test Hand**
- Post-Event compares your results with recorded matches between the two decks. That column was always empty. Ladder days are listed separately.
- Clusters show the current field. They mixed in decks from years back.
- The 1000-hand study no longer lists Standard opponents for a Modern deck.

**Match Log and Puzzles**
- Match Log shows the opponent's deck in a smaller window. It was cut to three dots.
- Puzzle inbox: Promote and Dismiss now act on the puzzle you selected. After sorting or filtering they could hit a different one. The list also no longer gives away the solution.

**Is my list legal?**
- Check Legality and the Legal column in My Decks now follow the real rules: 60 or more cards in the main deck, up to 15 in the sideboard, no more than 4 of a card across both. A 61-card deck was called illegal.
- My Decks now flags cards that rotated out or are misspelled, not only banned ones. Hover the warning to see which.
- The check no longer warns about old card data when the data is current.

**Deck window**
- Recent Lists shows how many copies each list plays. The numbers had disappeared.
- Sideboard plans from the Arena ladder only appear for Standard decks. Modern decks were shown Standard plans.

**Matchup Data**
- The matchup grid now opens on real match results for the decks people are playing, with the same names as every other screen. It used to open on an old MTGDecks table.
- Decks that a ban removed no longer take up a row.
- When your timeframe has too few matches, a cell uses results since the last ban, then older ones. A full star means your timeframe, an open star means older.
- It shows as many decks as fit with numbers you can read. A wider window fits more.

**Easier to read**
- Dashboard: deck names in the Win Rate table show in full. In a normal-sized window they were cut to three dots.
- MTGO League decks now say "5-0". They were shown as "1st" or "#7", but a League has no placings. Scout counts League 5-0s apart from top cuts.
- Breaker Math: the "Top cut" box now changes the whole answer; before, only the line beside it changed. Wrong advice about draws and tiebreakers is gone.
- Guides open with the newest first, and the date is on screen.
- EV vs Field, My Decks and Search: clearer headers, full deck names, and menus that no longer cut their text.
- Simulate says in plain words what each button does.

**Your deck against the whole field in Forge**
- Meta > Simulate has a new "Field in Forge" button (Pro mode). It plays your deck, or a list you paste, against each of the field's top decks with full Magic rules: 100 games each, about five minutes per opponent. "Top" sets how many.
- Results fill in as they finish. Press the button again to stop; finished matchups are remembered, so next time it only plays what changed.
- Recorded results are shown beside Forge's, and there is no overall score, because Forge's AI does not play like a person.

**Matchup win rates rest on far more matches**
- Decks in tournament results are now recognised by their cards instead of the name the player typed, and results from the public MTG_decklistcache collection were added (thanks to its maintainers). In Standard, matchups with at least 20 matches since the ban went from 62 to 116; Dimir Aggro, for one, had almost none before.
- Your deck's expected win rates may shift by a point or two because of it. The added results end on November 29, so there is nothing new for Modern after the ban.

**Match Log**
- Say why you lost: click "add" in the new last column of a loss and pick a reason, or type your own line. The line above the table adds them up for the matches you are looking at; hover it for the split by opponent.
- New line above the table: your win rate in game 1 against games 2 and 3, for the matches listed. Pick a deck to see where your sideboarding helps and where it costs you.
- Fixed: changing the filter, editing a match or syncing could freeze the app for most of a minute with a long log. It is instant now.

**Sideboard plans**
- A plan can say which version of the opposing deck it is for: My Decks > Sideboard Plans > Edit Plan > "Their build". It offers the versions in recent tournament lists (Eldrazi Tron has two right now), or type your own words. Your saved plans are unchanged.
- The IN and OUT columns line up again when one side has fewer different cards.

**Event Optimizer**
- "Games 2-3 (est.)" now fills in for every matchup where your loaded deck has a finished sideboard plan. It is an estimate from recorded results and the difficulty you gave the plan; hover it for how it is worked out.

**Event Hub**
- Fixed: the calendar showed every Sunday, and its events, one week too early.
- The RCQ count above the calendar is for the month shown, not every month.
- Buttons and the Competitive REL bar now look the way they were meant to; their styling was being ignored.
- Long tables (Deck Search, event lists, Ladder) refresh without a pause.

**The field you prepare for is paper**
- The Gauntlet and EV vs Field now start from paper lists since the last ban, like the Prep Checklist, because an RC is a paper event. Both say which field they used and how many lists it rests on.
- With under 300 paper lists (Standard and Pioneer right now) they use every event of the last 14 days and say so.
- To go back: untick "Paper field" on EV vs Field; on the Gauntlet untick "Paper only" or pick a number of days.

## 2026-12-30

**Real games in Forge**
- Meta > Simulate has a **Play in Forge** button (Pro mode). Forge is a full Magic rules engine with AI players. It plays the two decks' newest tournament lists, or the list you paste, at 100 games in three to five minutes, and shows the win rate with its margin, the play / draw split, and what recorded matches say. Press again to stop.
- The rules are right; the players are an AI that is fair with aggro and midrange and poor with control and combo. Checked against four Modern matchups with 700+ recorded matches each, it was about 19 points off on average, so watch it for how lists play out, not to pick a deck.
- It names the cards its AI cannot use (Scapeshift, Mishra's Bauble, Goblin Bombardment and others), because a deck full of them plays weaker there than in real life.

**Your data**
- Card legality now updates itself every week with the card download.
- "4-Color Control" and "Four-Color Control" are one deck everywhere.
- About 1,100 older events moved to the right side of Paper / Online: store leagues that were counted as online, and MTGO qualifiers that were counted as paper.
- The March to August predictions, made while deck names were unreliable, are gone. New ones are made every Monday and scored by the daily job.
- Card legality is current again. The app had been using the legality it stored the first time it saw each card, so legal cards from recent sets were flagged and banned cards passed. It now matches the banned lists as of 2026-12-27. Two of your saved lists now correctly show a card that has been banned since you saved them: Stormchaser's Talent in the Izzet Prowess RC Cincinnati list and Phlage in Boros Energy.
- Arena matches are filed under the format they were played in. Before, every match took the format of the screen that started the sync. 24 of your matches moved: ladder matches from Modern to Standard, Explorer to Pioneer, Historic to Historic, drafts and sealed to Limited. A draft pool is no longer turned into a saved deck.
- Every tournament knows again whether it was paper or online. The scraper had stopped recording that in early 2026; 4,976 events were fixed. The Paper / Online switch on the Dashboard no longer guesses from the event name.
- Brawl games are left out of the Arena import.

**Tournament prep**
- Event Optimizer has an **Open in Prep Checklist** button, and the checklist has **Open in Event Optimizer**. Both carry the deck across.
- The Prep Checklist works for a deck you have not saved: type the archetype, pick the format, press Open. It remembers the last one you typed.

**Search**
- Deck Search tells you when it is showing only the newest 500 lists, instead of saying "500 results" as if that were all of them.

**Dashboard**
- Meta Shift now shows how many decklists are behind each share ("4.7% (34)"), and marks a deck as "few lists" when New, Gone or Rising rests on fewer than 10 lists.

**Match Log**
- The format filter now lists every format you have matches in, so your Historic and Limited Arena matches can be picked directly instead of only showing under All.

**Calibration (Pro mode)**
- Cells involving a deck the sim is known to get wrong carry a "!" (hover for why): Amulet Titan, Living End and UW Control in Modern; Izzet Lessons, Izzet Spellementals, Mono Green Landfall and Selesnya Landfall in Standard.

**Deck Analyzer**
- The legality check no longer shows a green "Legal" when the card data behind it is old. It says how far back the data goes and tells you to check the official banned list. Reason: the app's stored legality is out of date for recent sets and recent bans (it flagged a legal Standard list and would pass a banned Modern card). The real fix, refreshing that data, is waiting on a yes.

**Simulate (Pro mode)**
- A simulated matchup now shows its margin: 53% from 200 games reads "+-6.9 pts", because a second run can land anywhere in that range.
- "Sim vs meta" no longer says the sim is wrong on a small gap or a handful of real matches. It says "too few to judge" or "inside the noise" when that is the truth.
- Matchups the sim is known to get wrong (Living End, Goryo's, decks piloted with another deck's logic, and others) are flagged with "!!" on the result and "!" in the Field table. Trust the direction there, not the number.

**Meta (Pro mode)**
- Predictions: the Actual column answers in the same unit as the call ("from 3.6%" ... "to 4.6%"), unscored rows say when their week ends (the daily job then scores them), and the status line says how current the list is.
- Calibration: a real win rate from fewer than 20 matches is shown on grey as "too few" and no longer colours the cell.

## 2026-12-29

**One rule for thin numbers, on every prep screen**
- A matchup needs 5 recorded matches to be shown at all and 20 to be called. Under 20 it reads "too few" instead of looking like a real number. Event Optimizer, Prep Checklist, EV vs Field, My Deck vs Field and the Dashboard now agree with each other.
- Verdicts use the same words everywhere: Favored, Unfavored, Close, No clear edge, Too few matches, No data.
- Columns that had nothing behind them are hidden (the games 2-3 estimate with no sideboard plan feeding it).

**Prep Checklist**
- Says which matchups still need a sideboard plan, which plan to test next, and marks a plan as "set, untested" until you have played it since the last ban.
- Click a row for a practice card: your plan with copies summed, your own record, a current list of the opposing deck.
- **Export summary** writes the checklist as one page you can print or paste.
- A plan with cards in and none out is called unfinished, not ready.

**Event Optimizer**
- New Plan column: yes, draft or no for each opposing deck.
- The prep package prints your whole sideboard plan per matchup, and includes a current list of the archetype when you have no saved deck.

**Fixes**
- A crash when opening the Prep Checklist is fixed.
- A selected table row keeps its green / red / amber cell colours.
