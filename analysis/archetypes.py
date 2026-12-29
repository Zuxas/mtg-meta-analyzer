"""
Archetype name normalization.

MTGTop8 uses inconsistent naming: "UR Prowess", "Izzet Prowess", "Jeskai Prowess",
"Blue-Red Aggro" etc. may all refer to the same deck. This module maps raw scraper
names to canonical names so analysis is consistent across events and time.

Four layers:
  1. Format pre-normalizer: fixes spacing/hyphen/case differences so
     "Mono-Green Landfall", "MonoGreen Landfall", "monogreen landfall"
     all reduce to the same string before alias lookup.
  2. Exact alias table: hard-coded known mappings (fast, deterministic).
  3. Fuzzy match fallback: uses thefuzz against the canonical name list
     (configurable threshold). Off by default for scraping; opt-in for
     analysis queries.
  4. KNN embedding classifier: uses deck card list → 768-dim embedding →
     K-Nearest Neighbors against known tournament decklists. Opt-in via
     card_list parameter. Requires card embeddings + trained KNN model.

Card-similarity detection (find_card_based_duplicates):
  Scans the DB for archetype pairs that share both a similar name AND
  a similar mainboard (≥N of 75 cards in common). Safe to run at any time
  — it only reads, never writes. Use --card-similarity in the CLI to review
  and approve merges interactively.

Usage:
    from analysis.archetypes import normalize

    canonical = normalize("UR Prowess")         # -> "Izzet Prowess"
    canonical = normalize("Mono-Green Landfall")# -> "Mono Green Landfall"
    canonical = normalize("Unknown Deck Name")  # -> "Unknown Deck Name" (unchanged)

To add mappings, edit ALIASES below or call register_alias() at runtime.
To rebuild the canonical list from the DB, call build_canonical_list().
"""

import re

from thefuzz import process as fuzz_process


# ---------------------------------------------------------------------------
# Name format pre-normalizer
# Runs BEFORE alias lookup so spelling/punctuation variants collapse to the
# same key without requiring a separate alias entry for every permutation.
# ---------------------------------------------------------------------------

# Colour sets -> canonical guild / shard / wedge name. Abbreviations are
# looked up by their SET of letters, so every letter order ('UR', 'RU',
# 'WUB', 'BWU', ...) maps to the same name.
_COLOR_PAIR_NAMES = {
    frozenset(k): v for k, v in {
        "wu": "Azorius", "ub": "Dimir", "br": "Rakdos", "rg": "Gruul",
        "gw": "Selesnya", "wb": "Orzhov", "ur": "Izzet", "bg": "Golgari",
        "rw": "Boros", "gu": "Simic",
        "wub": "Esper", "ubr": "Grixis", "brg": "Jund", "rgw": "Naya",
        "gwu": "Bant", "wbg": "Abzan", "urw": "Jeskai", "bgu": "Sultai",
        "rwb": "Mardu", "gur": "Temur",
    }.items()
}


def _fix_mono_prefix(name: str) -> str:
    """'MonoRed', 'Mono-Red', 'mono red' -> 'Mono Red'"""
    return re.sub(
        r'\bmono[-\s]?([a-z])',
        lambda m: "Mono " + m.group(1).upper(),
        name,
        flags=re.IGNORECASE,
    )


def _expand_color_abbrev(name: str) -> str:
    """
    Replace two/three-letter color abbreviations with guild/shard/wedge names,
    in any letter order: 'UR Prowess' / 'RU Prowess' -> 'Izzet Prowess',
    'WUB Control' / 'BWU Control' -> 'Esper Control'. Every standalone word
    token is checked, not just a leading one; repeated letters ('UUR') and
    other words are left alone.
    """
    def _replace(m):
        token = m.group(1).lower()
        colors = frozenset(token)
        if len(colors) != len(token):
            return m.group(1)
        return _COLOR_PAIR_NAMES.get(colors, m.group(1))

    # Three-letter first (more specific), then two-letter. A token cut off
    # by a source's ellipsis ('Madness Bur...') is a word fragment, not colours.
    name = re.sub(r'\b([A-Za-z]{3})\b(?!\.\.\.|\u2026)', _replace, name)
    name = re.sub(r'\b([A-Za-z]{2})\b(?!\.\.\.|\u2026)', _replace, name)
    return name


def pre_normalize(name: str) -> str:
    """
    Light formatting clean-up applied before alias lookup.
    Does NOT rename decks — only standardises spacing/case/abbreviations
    so that 'Mono-Green Landfall', 'MonoGreen landfall', 'mono green landfall'
    all produce the same string.
    """
    if not name:
        return name
    # Title-case
    result = name.strip().title()
    # Fix apostrophe casing: title() turns "Goryo's" into "Goryo'S"
    result = re.sub(r"'([A-Z])", lambda m: "'" + m.group(1).lower(), result)
    # Fix Mono prefix ("Mono-Green" -> "Mono Green", "Monogreen" -> "Mono Green")
    result = _fix_mono_prefix(result)
    # Expand color abbreviations in leading position
    result = _expand_color_abbrev(result)
    # Collapse multiple spaces
    result = re.sub(r' {2,}', ' ', result).strip()
    return result


# ---------------------------------------------------------------------------
# Alias table
# Format:  "raw name (lowercase)": "Canonical Name"
# Keep entries lowercase on the left side so matching is case-insensitive.
# ---------------------------------------------------------------------------

ALIASES = {
    # --- Izzet / UR Prowess ---
    "ur prowess":              "Izzet Prowess",
    "blue red prowess":        "Izzet Prowess",
    "blue-red prowess":        "Izzet Prowess",
    "izzet spells":            "Izzet Prowess",

    # --- Mono Red Aggro ---
    "red deck wins":           "Mono Red Aggro",
    "rdw":                     "Mono Red Aggro",
    "mono-red aggro":          "Mono Red Aggro",
    "mono red":                "Mono Red Aggro",

    # --- Azorius Control ---
    "uw control":              "Azorius Control",
    "white blue control":      "Azorius Control",
    "white-blue control":      "Azorius Control",
    "azorius tempo":           "Azorius Control",

    # --- Dimir Midrange ---
    "ub midrange":             "Dimir Midrange",
    "blue black midrange":     "Dimir Midrange",
    "blue-black midrange":     "Dimir Midrange",
    "dimir control":           "Dimir Midrange",

    # --- Domain Ramp ---
    "5c ramp":                 "Domain Ramp",
    "five color ramp":         "Domain Ramp",
    "5 color ramp":            "Domain Ramp",
    "domain":                  "Domain Ramp",
    "naya domain":             "Domain Ramp",

    # --- Mono Green Aggro / Stompy ---
    "green stompy":            "Mono Green Aggro",
    "mono-green aggro":        "Mono Green Aggro",
    "mono green stompy":       "Mono Green Aggro",
    "green aggro":             "Mono Green Aggro",

    # --- Jeskai Control ---
    "uwr control":             "Jeskai Control",
    "jeskai tempo":            "Jeskai Control",

    # --- Boros Aggro ---
    "rw aggro":                "Boros Aggro",
    "red white aggro":         "Boros Aggro",
    "red-white aggro":         "Boros Aggro",

    # --- Gruul Aggro ---
    "rg aggro":                "Gruul Aggro",
    "red green aggro":         "Gruul Aggro",
    "gruul monsters":          "Gruul Aggro",

    # --- Pioneer / Modern additions ---
    "rakdos midrange":         "Rakdos Midrange",
    "br midrange":             "Rakdos Midrange",
    "black red midrange":      "Rakdos Midrange",

    "lotus field":             "Lotus Combo",
    "lotus combo":             "Lotus Combo",

    "humans":                  "5C Humans",
    "5c humans":               "5C Humans",
    "five color humans":       "5C Humans",
    "five-color humans":       "5C Humans",

    "living end":              "Living End",
    "cascade living end":      "Living End",

    "rhinos":                  "Temur Rhinos",
    "temur rhinos":            "Temur Rhinos",
    "crashing footfalls":      "Temur Rhinos",

    # --- WUBRG color-code patterns (melee.gg) ---
    "w-u-b-g goryo's vengeance": "Goryo's Vengeance",
    "w-u-b-g goryo'S vengeance": "Goryo's Vengeance",
    "w-u-b-g overlords":       "Four-Color Overlords",
    "w-u-b-g beanstalk":       "Four-Color Beanstalk",
    "w-u-b-g":                 "Four-Color",
    "w-u-r-g domain":          "Four-Color Domain",
    "w-u-r-g aggro":           "Four-Color Aggro",
    "w-u-r-g":                 "Four-Color",
    "w-u-b-r control":         "Four-Color Control",
    "w-u-b-r":                 "Four-Color",
    "w-r-b-g":                 "Four-Color",

    # --- Five-Color standardization ---
    "five-color bring to light": "5C Bring To Light",
    "five-color landfall":     "5C Landfall",
    "five-color niv-mizzet":   "5C Niv-Mizzet",
    "five-color ramp":         "5C Ramp",
    "five-color combo":        "5C Combo",
    "five-color control":      "5C Control",

    # --- Apostrophe fixes ---
    "goryo's":                 "Goryo's Vengeance",
    "esper goryo's":           "Goryo's Vengeance",

    # --- Additional Standard aliases ---
    "4/5c control":            "Four-Color Control",
    "izzet soul cauldron":     "Izzet Cauldron",
    "ur soul cauldron":        "Izzet Cauldron",
    "izzet aggro":             "Izzet Aggro",
    "ur aggro":                "Izzet Aggro",
    "izzet control":           "Izzet Control",
    "ur control":              "Izzet Control",
    "azorius aggro":           "Azorius Aggro",
    "uw aggro":                "Azorius Aggro",

    # --- Melee published names, approved one by one 2026-10-02 from the cross-format review
    #     (alias-review-20261002-144519); the same deck in every format where each appears.
    #     Explicit keys only -- no general companion-suffix rule ('(Kaheera)' stays meaningful
    #     elsewhere). Colour-only names ('Izzet', 'Jeskai') and 'Boros Aggro' are never aliased. ---
    "azorius control (kaheera)": "Azorius Control",
    "jeskai control (kaheera)":  "Jeskai Control",
    "temur living end":          "Living End",
    "w-u-r-g domain zoo":        "Domain Zoo",
    "w-u-b-r-g domain zoo":      "Domain Zoo",
    "mono green amulet titan":   "Amulet Titan",   # Modern-only in the data (the 21 'Standard'
                                                   # slots were a mis-tagged Modern event)

    # --- Modern: Amulet Titan (splash variants → canonical) ---
    "simic amulet titan":      "Amulet Titan",
    "selesnya amulet titan":   "Amulet Titan",
    "naya amulet titan":       "Amulet Titan",
    "izzet amulet titan":      "Amulet Titan",
    "grixis amulet titan":     "Amulet Titan",
    "jund amulet titan":       "Amulet Titan",
    "orzhov amulet titan":     "Amulet Titan",
    "golgari amulet titan":    "Amulet Titan",
    "esper amulet titan":      "Amulet Titan",
    "azorius amulet titan":    "Amulet Titan",

    # --- Modern: Eldrazi / Tron family ---
    "colorless eldrazi tron":  "Eldrazi Tron",
    "colorless eldrazi":       "Eldrazi Tron",
    "mono green tron":         "Eldrazi Tron",
    "colorless tron":          "Eldrazi Tron",
    "colorless":               "Eldrazi Tron",

    # --- Modern: Goryo's Vengeance (color labels → canonical) ---
    "esper goryo's vengeance":        "Goryo's Vengeance",
    "four-color goryo's vengeance":   "Goryo's Vengeance",
    "grixis goryo's vengeance":       "Goryo's Vengeance",
    "4c goryo's":                     "Goryo's Vengeance",
    "4cc goryo's":                    "Goryo's Vengeance",

    # --- Modern: Murktide (Dimir is canonical) ---
    "izzet murktide":          "Dimir Murktide",
    "grixis murktide":         "Dimir Murktide",

    # --- Modern: Affinity (Izzet is canonical) ---
    "affinity":                "Izzet Affinity",
    "jeskai affinity":         "Izzet Affinity",
    "azorius affinity":        "Izzet Affinity",
    "grixis affinity":         "Izzet Affinity",
    "abzan affinity":          "Izzet Affinity",
    "boros affinity":          "Izzet Affinity",
    "w-u-r-g affinity":        "Izzet Affinity",
    "temur affinity":          "Izzet Affinity",
    "mono green affinity":     "Izzet Affinity",
    "simic affinity":          "Izzet Affinity",
    "orzhov affinity":         "Izzet Affinity",
    "gruul affinity":          "Izzet Affinity",
    "wurg affinity":           "Izzet Affinity",
    "wbrg affinity":           "Izzet Affinity",
    "w-u-b-g affinity":        "Izzet Affinity",
    "bant affinity":           "Izzet Affinity",
    "mardu affinity":          "Izzet Affinity",
    "mono red affinity":       "Izzet Affinity",
    "affinity neoform":        "Izzet Affinity",

    # --- Modern: Neoform (Simic is canonical) ---
    "neoform":                 "Simic Neoform",
    "w-u-b-r-g neoform":      "Simic Neoform",
    "jeskai neoform":          "Simic Neoform",
    "bant neoform":            "Simic Neoform",
    "temur neoform":           "Simic Neoform",

    # --- Modern: Merfolk ---
    "mono blue merfolk":       "Merfolk",
    "simic merfolk":           "Merfolk",

    # --- Modern: Burn ---
    "boros burn":              "Burn",
    "mono red burn":           "Burn",

    # --- Modern: 8-Rack ---
    "10-rack":                 "8-Rack",
    "mono black 8-rack":       "8-Rack",
    "orzhov 8-rack":           "8-Rack",

    # --- Modern: Birthing Ritual (Simic is canonical) ---
    "abzan birthing ritual":   "Simic Birthing Ritual",
    "jund birthing ritual":    "Simic Birthing Ritual",

    # --- Modern: Grinding Breach variants ---
    "esper grinding breach":   "Grinding Breach",
    "grixis grinding breach":  "Grinding Breach",
    "bant grinding breach":    "Grinding Breach",

    # --- Standard: Pixie (Esper is canonical) ---
    "esper pixies":            "Esper Pixie",
    "orzhov pixie":            "Esper Pixie",
    "abzan pixie":             "Esper Pixie",
    "jeskai pixie":            "Esper Pixie",
    "mardu pixie":             "Esper Pixie",
    "dimir pixie":             "Esper Pixie",

    # --- Standard: Cauldron (Izzet is canonical) ---
    "vivi cauldron":           "Izzet Cauldron",
    "jeskai cauldron":         "Izzet Cauldron",
    "golgari cauldron":        "Izzet Cauldron",
    "sultai cauldron":         "Izzet Cauldron",
    "temur cauldron":          "Izzet Cauldron",
    "dimir cauldron":          "Izzet Cauldron",
    "simic cauldron":          "Izzet Cauldron",
    "izzet vivi cauldron":     "Izzet Cauldron",
    "cauldron":                "Izzet Cauldron",

    # --- Standard: Overlords (small splash variants → Four-Color) ---
    "domain overlords":        "Four-Color Overlords",
    "colorless overlords":     "Four-Color Overlords",
    "abzan overlords":         "Four-Color Overlords",
    "naya overlords":          "Four-Color Overlords",
    "esper overlords":         "Four-Color Overlords",
    "jeskai overlords":        "Four-Color Overlords",

    # --- Standard: Beanstalk (Four-Color is canonical; small splashes consolidate) ---
    "sultai beanstalk":        "Four-Color Beanstalk",

    # --- Standard: Spellementals fix ---
    "dimir spellementals":     "Izzet Spellementals",
    "spellementals":           "Izzet Spellementals",
    "spellmental":             "Izzet Spellementals",
    "spellementals":           "Izzet Spellementals",

    # --- Standard: Rhythm ---
    "simic nature's rhythm":   "Simic Rhythm",
    "five-color rhythm":       "Simic Rhythm",

    # --- Standard: Convoke (small variants) ---
    "simic convoke":           "Jeskai Convoke",
    "izzet convoke":           "Jeskai Convoke",
    "mono white convoke":      "Boros Convoke",

    # --- Standard: other consolidations ---
    "azorius midrange":        "Azorius Control",
    "azorious control":        "Azorius Control",
    "grull aggro":             "Gruul Aggro",
    "red deck wins":           "Mono Red Aggro",

    # --- Pioneer: Greasefang color variants ---
    # Esper/Orzhov are NOT folded into Abzan: Tom's phase-2 review + a mainboard
    # color-identity scan of the 1086 "Greasefang Parhelion" decks showed the
    # majority are Orzhov (561) vs Abzan (473), with real Esper (32) / Mardu (5)
    # builds. Keep the color variants distinct (matchup precision); color is
    # resolved from the decklist, not forced by alias. See
    # docs/reports/2026-12-28-pioneer-greasefang-variants.md.

    # --- Pioneer: Sacrifice (Jund is canonical) ---
    "rakdos sacrifice":        "Jund Sacrifice",
    "golgari sacrifice":       "Jund Sacrifice",

    # --- Pioneer: Creativity (small variants) ---
    "jund creativity":         "Izzet Creativity",
    "w-u-b-r-g indomitable creativity": "Izzet Creativity",
    "rakdos creativity":       "Izzet Creativity",
    "boros creativity":        "Izzet Creativity",

    # --- Pioneer consolidation (2026-12-28, #95; Claude+Tom reviewed) ---
    # Only the merges Claude and Tom AGREED on. Rejected/pending-audit cases
    # (blanket Greasefang->Abzan, Grixis->Izzet Phoenix, Bloodletter->Waste
    # Not, generic Jund->Sacrifice, Jund Biotech, the Greasefang/Creativity
    # *family* rollup) are deliberately NOT here -- see
    # docs/reports/2026-12-28-pioneer-archetype-consolidation.md.
    "enigmatic incarnatio...":    "Enigmatic Incarnation",  # truncation bug
    "lotus field combo":          "Lotus Combo",
    "amalia combo":               "Amalia Life",
    "izzet phoenix":              "Arclight Phoenix",
    "izzet arclight":             "Arclight Phoenix",
    "the rock":                   "Golgari Midrange",
    "the rock (golgari control)": "Golgari Midrange",
    "jund sac":                   "Jund Sacrifice",
    "devotion to green":          "Mono Green Devotion",
    "green devotion":             "Mono Green Devotion",
    "mono w humans":              "Mono White Humans",
    "rainbow humans":             "5C Humans",
    "lumra scapeshift":           "Lumra Scapeshift",
    "lumra's scapeshift":         "Lumra Scapeshift",

    # --- Legacy: Reanimator (Dimir is canonical) ---
    "w-u-b-g reanimator":      "Dimir Reanimator",
    "reanimator":              "Dimir Reanimator",
    "jund reanimator":         "Dimir Reanimator",
    "rakdos reanimator":       "Dimir Reanimator",
    "golgari reanimator":      "Dimir Reanimator",
    "w-u-b-r-g reanimator":    "Dimir Reanimator",
    "colorless reanimator":    "Dimir Reanimator",

    # --- Legacy: Cephalid Breakfast ---
    "w-u-b-g cephalid breakfast": "Cephalid Breakfast",
    "esper cephalid breakfast":   "Cephalid Breakfast",
    "w-u-b-g cephalid breakfast (yorion)": "Cephalid Breakfast",
    "sultai cephalid breakfast":  "Cephalid Breakfast",
    "colorless cephalid breakfast": "Cephalid Breakfast",
    "cephalid breakfast (yorion)": "Cephalid Breakfast",
    "nadu breakfast":             "Cephalid Breakfast",

    # --- Legacy: Sneak And Show ---
    "w-u-b-r-g sneak and show":  "Sneak And Show",
    "w-u-b-g sneak and show":    "Sneak And Show",
    "simic show and tell":       "Sneak And Show",
    "colorless sneak and show":  "Sneak And Show",
    "dimir show and tell":       "Sneak And Show",

    # --- Legacy: Omni-Tell ---
    "w-u-b-g omni-tell":        "Omni-Tell",
    "w-u-b-r-g omni-tell":      "Omni-Tell",

    # --- Legacy: Death And Taxes (consolidate color splashes) ---
    "orzhov death and taxes (yorion)": "Death And Taxes",
    "orzhov death and taxes":    "Death And Taxes",
    "death and taxes (yorion)":  "Death And Taxes",
    "mardu death and taxes":     "Death And Taxes",
    "orzhov death & taxes":      "Death And Taxes",
    "esper death and taxes":     "Death And Taxes",
    "esper death & taxes":       "Death And Taxes",
    "five-color death & taxes":  "Death And Taxes",
    "abzan death & taxes":       "Death And Taxes",
    "colorless death and taxes (yorion)": "Death And Taxes",
    "abzan death and taxes":     "Death And Taxes",
    "abzan death and taxes (yorion)": "Death And Taxes",

    # --- Legacy: Doomsday (all variants → canonical) ---
    "sultai doomsday":           "Doomsday",
    "dimir tempo doomsday":      "Doomsday",
    "dimir doomsday":            "Doomsday",
    "esper doomsday":            "Doomsday",
    "sultai tempo doomsday":     "Doomsday",
    "nbc doomsday":              "Doomsday",
    "w-u-b-r-g doomsday":        "Doomsday",

    # --- Legacy: Storm variants ---
    "u-b-r-g the epic storm":   "The Epic Storm",
    "storm":                    "The Epic Storm",
    "u-b-r-g beseech storm":    "Beseech Storm",
    "rakdos beseech storm":     "Beseech Storm",

    # --- Legacy: Oops All Spells ---
    "u-b-r-g oops! all spells": "Oops! All Spells",

    # --- Legacy: WUBRG generic codes ---
    "w-u-b-r-g":               "5C Control",
    "u-b-r-g":                 "Four-Color",
    "w-u-r-g beanstalk":       "Four-Color Beanstalk",

    # --- Pauper: Affinity (Grixis is canonical) ---
    # 'esper affinity' removed 2026-09-29: the one Esper list scores 0.45 vs
    # Grixis Affinity (docs/audits/2026-09-29-pending-renames.md) -- a different deck.
    "dimir affinity":          "Grixis Affinity",
    "rakdos affinity":         "Grixis Affinity",
    "jund affinity":           "Grixis Affinity",
    "mono blue affinity":      "Grixis Affinity",
    "w-u-b-r affinity":       "Grixis Affinity",
    "colorless affinity":      "Grixis Affinity",

    # --- Pauper: Bogles (Selesnya is canonical) ---
    "naya bogles":             "Selesnya Bogles",
    "bant bogles":             "Selesnya Bogles",
    "w-u-r-g bogles":         "Selesnya Bogles",
    "golgari bogles":          "Selesnya Bogles",
    "abzan bogles":            "Selesnya Bogles",
    "azorius bogles":          "Selesnya Bogles",
    "mono white bogles":       "Selesnya Bogles",

    # --- Pauper: Elves (Mono Green is canonical) ---
    "golgari elves":           "Mono Green Elves",
    "temur elves":             "Mono Green Elves",
    "w-u-b-g elves":           "Mono Green Elves",
    "w-u-b-r-g elves":         "Mono Green Elves",
    "sultai elves":            "Mono Green Elves",
    "gruul elves":             "Mono Green Elves",
    "w-u-r-g elves":           "Mono Green Elves",

    # --- Pauper: Slivers → 5C Slivers ---
    "w-u-b-r-g slivers":      "5C Slivers",
    "w-u-r-g slivers":        "5C Slivers",
    "naya slivers":            "5C Slivers",
    "abzan slivers":           "5C Slivers",
    "boros slivers":           "5C Slivers",
    "grixis slivers":          "5C Slivers",
    "golgari slivers":         "5C Slivers",
    "bant slivers":            "5C Slivers",

    # --- Pauper: Dredge → Jund Dredge ---
    "w-b-r-g dredge":         "Jund Dredge",
    "u-b-r-g dredge":         "Jund Dredge",
    "golgari dredge":          "Jund Dredge",
    "mono red dredge":         "Jund Dredge",
    "grixis dredge":           "Jund Dredge",
    "abzan dredge":            "Jund Dredge",
    "rakdos dredge":           "Jund Dredge",

    # --- Pauper: WUBRG generic codes ---
    "w-u-b-r cycle storm":    "Cycle Storm",
    "u-b-r-g poison storm":   "Poison Storm",
    "u-b-r-g turbo fog":      "Turbo Fog",
    "w-u-r-g tron":           "Four-Color Tron",
    "w-u-b-r-g tron":         "5C Tron",
    "u-b-r-g tron":           "Four-Color Tron",
    "w-b-r-g synthesizer":    "Four-Color Synthesizer",
    "w-u-b-r caw-gates":      "Four-Color Caw-Gates",
    "w-u-b-r-g aggro":        "5C Aggro",
    "u-b-r-g reanimator":     "Four-Color Reanimator",

    # --- Junk entries (map to empty so they're recognized as bad) ---
    "decklist":                "",
    "all other decklists":     "",
    "rogue decklists":         "",
    "others":                  "",
    "other":                   "",
    # --- Spelling variants merged 2026-09-28 (same deck: identical words after
    #     &/and, U/Blue, plural, 4C/Four-Color, word order; card profiles >= 0.90
    #     cosine in EVERY format where both appear, last 365 days) ---
    '4/5c birthing ritual value': '4/5C Value Birthing Ritual',
    '4c control': 'Four-Color Control',
    '4c value birthing ritual': '4C Birthing Ritual Value',
    '8 cast': '8-Cast',
    'blue artifacts': 'Artifacts Blue',
    'bogle': 'Bogles',
    'caw-gates': 'Caw Gates',
    'death & taxes': 'Death And Taxes',
    'eldrazis': 'Eldrazi',
    'esper goryos': 'Esper Goryo',
    'four-color elemental...': '4C Elementals',
    'g cloudpost': 'Green Cloudpost',
    'g post': 'Green Post',
    'golgari garden': 'Golgari Gardens',
    'izzet sneak & show': 'Izzet Sneak And Show',
    'merfolks': 'Merfolk',
    'momo white': 'Momo-White',
    'mono b helm': 'Mono Black Helm',
    'mono black necrodominance aggro': 'Mono Black Aggro Necrodominance',
    'mono g landfall': 'Mono Green Landfall',
    'mono r madness': 'Mono Red Madness',
    'mono r rally': 'Mono Red Rally',
    'mono r stompy': 'Mono Red Stompy',
    'mono u belcher': 'Mono Blue Belcher',
    'mono u delver': 'Mono Blue Delver',
    'mono u faeries': 'Mono Blue Faeries',
    'mono u terror': 'Mono Blue Terror',
    'mono-blue terror': 'Mono Blue Terror',
    'mono-red madness': 'Mono Red Madness',
    'ninjas': 'Ninja',
    'omni show': 'Omni - Show',
    'oops all spells': 'Oops! All Spells',
    'oops, all spells!': 'Oops! All Spells',
    'r madness': 'Red Madness',
    'rally red': 'Red Rally',
    'sneak & show': 'Sneak And Show',
    'tron monster': 'Monster Tron',
    'tron monsters': 'Monster Tron',
    'u post': 'Blue Post',
    'u terror': 'Blue Terror',
    'u tron': 'Blue Tron',
    'urza tron': 'Urzatron',
    'w stax': 'White Stax',
    'walls spy': 'Spy Walls',
    'weenie white': 'White Weenie',
    'welder-cam': 'Welder Cam',
    # --- Pauper spellings merged 2026-09-29 (audit docs/audits/2026-09-29-pending-renames.md):
    # title-casing left these split from their real group. Pauper mainboard cosine vs the
    # target: Mono U Fae 0.989, Mono Blue Fae 0.959, Ww Heroics 0.980, Mono W Heroic 0.948.
    # Bare 'Faeries' / 'Heroic' stay apart on purpose (Dimir Faeries / Boros Heroic elsewhere).
    'mono u fae': 'Mono Blue Faeries',
    'mono blue fae': 'Mono Blue Faeries',
    'ww heroics': 'Mono White Heroic',
    'ww heroic': 'Mono White Heroic',
    'mono w heroic': 'Mono White Heroic',

    # --- spelling variants of one name, generated 2026-12-29 ---
    # Same letters up to punctuation/spacing/plural AND mainboard cosine >= 0.80 in
    # every format both spellings appear in. Minority spelling -> majority spelling.
    # (docs/reports/2026-12-29-spelling-variant-merge.md)
    "0 cast": "0-Cast",
    "12 post": "12 - Post",
    "12-post": "12 - Post",
    "4 color control": "4-Color Control",
    "4-land spy": "4 Land Spy",
    "45c aggro": "4/5C Aggro",
    "4c elemental": "4C Elementals",
    "4c rhinos": "4C Rhino",
    "4cbeans": "4C Beans",
    "4color control": "4-Color Control",
    "5c zoo`": "5C Zoo",
    "5cdomain": "5C Domain",
    "6-land spy": "6 Land Spy",
    "8 mulch": "8-Mulch",
    "8cast": "8-Cast",
    "all spells!": "All Spells",
    "allspells": "All Spells",
    "alluren show": "Alluren-Show",
    "allurenshow": "Alluren-Show",
    "aluren & tell": "Aluren Tell",
    "aluren show": "Alurenshow",
    "aluren&tell": "Aluren Tell",
    "aluren-show": "Alurenshow",
    "alurentell": "Aluren Tell",
    "azorious familiar": "Azorious Familiars",
    "azorius caw gates": "Azorius Cawgate",
    "azorius caw-gates": "Azorius Cawgate",
    "azorius cawgates": "Azorius Cawgate",
    "azorius familiar": "Azorius Familiars",
    "azorius gate": "Azorius Gates",
    "azorius heroics": "Azorius Heroic",
    "azorius spirit": "Azorius Spirits",
    "bant alurentell": "Bant Aluren Tell",
    "bant bean": "Bant Beans",
    "bant rhinos": "Bant Rhino",
    "bant+ beans": "Bant Beans",
    "birthing 4c value": "Birthing 4Cvalue",
    "blue posts": "Blue Post",
    "bluepost": "Blue Post",
    "boggle": "Boggles",
    "boros fire design": "Boros F.I.R.E. Design",
    "boros heroics": "Boros Heroic",
    "breach station combo": "Breach-Station Combo",
    "broodscales": "Broodscale",
    "caw - gates": "Caw Gates",
    "caw gate": "Caw Gates",
    "cawgate": "Caw Gates",
    "cawgates": "Caw Gates",
    "cloudpost/tron ramp": "Cloudpost / Tron Ramp",
    "cryoglates": "Cryoglate",
    "cutter-affinity": "Cutter Affinity",
    "cyclestorm": "Cycle Storm",
    "dimir faerie": "Dimir Faeries",
    "dimir familiar": "Dimir Familiars",
    "dimir frog eyes": "Dimir Frogeyes",
    "dimir rogues": "Dimir Rogue",
    "dimir tempo - fantasticar": "Dimir Tempo Fantasticar",
    "dimir-kaito": "Dimir Kaito",
    "domain rhino": "Domain Rhinos",
    "doomsday fantasticar": "Doomsday - Fantasticar",
    "echo of eons - mission": "Echo Of Eons Mission",
    "eldra ramp temur": "Eldra Ramptemur",
    "eldra tron": "Eldratron",
    "eldrazi ramp through the breach": "Eldrazi Ramp - Through The Breach",
    "eldrazi-tron": "Eldrazi Tron",
    "elfe": "Elfes",
    "elfo": "Elfos",
    "elves!": "Elves",
    "ensoul artifacts": "Ensoul Artifact",
    "esper affinity ninja": "Esper Affinity Ninjas",
    "esper mid-range": "Esper Midrange",
    "esper taxes": "Esper & Taxes",
    "esperstoneblade": "Esper Stoneblade",
    "etron": "E-Tron",
    "faerie": "Faeries",
    "familiar": "Familiars",
    "flickertron": "Flicker Tron",
    "garden": "Gardens",
    "glint blade": "Glintblade",
    "goblin": "Goblins",
    "golgari dragon": "Golgari Dragons",
    "golgari foods": "Golgari Food",
    "golgari loampox": "Golgari Loam Pox",
    "golgari small pox": "Golgari Smallpox",
    "goryo": "Goryos",
    "green posts": "Green Post",
    "grixis wizard": "Grixis Wizards",
    "grixisaffinity": "Grixis Affinity",
    "grull monster": "Grull Monsters",
    "gruul monster's": "Gruul Monster",
    "hammertime": "Hammer Time",
    "hardened scale": "Hardened Scales",
    "hot dog": "Hot Dogs",
    "izzet coristeel": "Izzet Cori-Steel",
    "izzet delver?": "Izzet Delver",
    "izzet lesson": "Izzet Lessons",
    "izzet ottercutter": "Izzet Otter-Cutter",
    "izzet prowes": "Izzet Prowess",
    "izzet spellemental": "Izzet Spellementals",
    "izzet weldercam": "Izzet Welder Cam",
    "izzet wizard": "Izzet Wizards",
    "izzet-cutter prowess": "Izzet Cutter Prowess",
    "jeskai lesson": "Jeskai Lessons",
    "jewel": "Jewels",
    "jund :(": "Jund",
    "jund garden": "Jund Gardens",
    "jund wildfires": "Jund Wildfire",
    "karnforge": "Karn Forge",
    "land": "Lands",
    "living ends": "Living End",
    "living-end": "Living End",
    "livingend": "Living End",
    "martyr' life": "Martyr Life",
    "martyr's life": "Martyrs Life",
    "miracle": "Miracles",
    "mono b coffer": "Mono B Coffers",
    "mono b vampire": "Mono B Vampires",
    "mono black aggro - necrodominance": "Mono Black Aggro Necrodominance",
    "mono black coffer": "Mono Black Coffers",
    "mono black control ring": "Mono Black Control - Ring",
    "mono black reanimator!": "Mono Black Reanimator",
    "mono black wastenot": "Mono Black Waste Not",
    "mono blue artifact": "Mono Blue Artifacts",
    "mono blue elemental": "Mono Blue Elementals",
    "mono gelves": "Mono G Elves",
    "mono r pinger": "Mono R Pingers",
    "mono red goblin": "Mono Red Goblins",
    "mono u spirit": "Mono U Spirits",
    "mudlock": "Mud Lock",
    "myr retriever - altar": "Myr Retriever Altar",
    "naya ephemerate gate...": "Naya Ephemerate Gates",
    "ninja's": "Ninja",
    "ninjas!": "Ninja",
    "niv-to light": "Niv To Light",
    "niv-to-light": "Niv To Light",
    "omni-show": "Omni - Show",
    "omnishow": "Omni - Show",
    "omnitell": "Omni-Tell",
    "ooops!": "Ooops",
    "oops all spell": "Oops! All Spells",
    "oops all spells!": "Oops! All Spells",
    "oops! all spell": "Oops! All Spells",
    "oops, all spells": "Oops! All Spells",
    "oops,all spells!": "Oops! All Spells",
    "orzhov (yorion)": "Orzhov Yorion",
    "orzhov glint blade": "Orzhov Glintblade",
    "orzhov ninja": "Orzhov Ninjas",
    "orzhov yorion & taxes": "Orzhov Yorion Taxes",
    "painters": "Painter",
    "petitioner": "Petitioners",
    "pizzacombo": "Pizza Combo",
    "poisonstorm": "Poison Storm",
    "rakdos demon": "Rakdos Demons",
    "rakdos lizard": "Rakdos Lizards",
    "rakdos vamp": "Rakdos Vamps",
    "rakdos vampire": "Rakdos Vampires",
    "rakdos-vamp": "Rakdos Vamps",
    "redstorm": "Red Storm",
    "rubystorm": "Ruby Storm",
    "rumble lands": "Rumble Land",
    "selesnya auras": "Selesnya Aura",
    "show & tell": "Show&Tell",
    "show aluren": "Show & Aluren",
    "simic aluren-tell": "Simic Aluren & Tell",
    "simic omni - show": "Simic Omni-Show",
    "simic omni-tell": "Simic Omnitell",
    "simic turbo fog": "Simic Turbofog",
    "simicdelver": "Simic Delver",
    "sneak&show": "Sneak Show",
    "sneakshow": "Sneak Show",
    "spy elfs": "Spy Elf",
    "spy wall": "Spy Walls",
    "spywalls combo": "Spy Walls Combo",
    "temur rhino": "Temur Rhinos",
    "temur roaming elementals": "Temur Roaming Elemental",
    "tes car": "Tescar",
    "trini-tron": "Trini Tron",
    "trinitron": "Trini Tron",
    "trinitron karn": "Trini Tron Karn",
    "trinitronkarn": "Trini Tron Karn",
    "turbo-fog": "Turbo Fog",
    "turbofog": "Turbo Fog",
    "wall-spy": "Wall Spy",
    "weldercam": "Welder Cam",
    "white weenies": "White Weenie",
    "wubg goryo": "W-U-B-G Goryo's",
}

# Reverse lookup: canonical -> canonical (so we don't change already-canonical names)
# Signature card per archetype — used for scatter plot card art bubbles
SIGNATURE_CARDS = {
    # Modern
    "Boros Energy":        "Ocelot Pride",
    "Izzet Prowess":       "Slickshot Show-Off",
    "Dimir Murktide":      "Murktide Regent",
    "Amulet Titan":        "Primeval Titan",
    "Izzet Affinity":      "Mox Opal",
    "Grinding Breach":     "Underworld Breach",
    "Jeskai Blink":        "Phelia, Exuberant Shepherd",
    "Orzhov Blink":        "Ephemerate",
    "Eldrazi Tron":        "Ugin, the Spirit Dragon",
    "Domain Zoo":          "Tribal Flames",
    "Mono Red Aggro":      "Monastery Swiftspear",
    "Ruby Storm":          "Ruby Medallion",
    "Goryo's Vengeance":   "Goryo's Vengeance",
    "Living End":          "Living End",
    "Golgari Yawgmoth":    "Yawgmoth, Thran Physician",
    "Simic Birthing Ritual": "Birthing Ritual",
    "Merfolk":             "Lord of Atlantis",
    "8-Rack":              "The Rack",
    "Burn":                "Lightning Bolt",
    "Temur Rhinos":        "Crashing Footfalls",
    "Dimir Midrange":      "Psychic Frog",
    "Simic Neoform":       "Neoform",
    "Eldrazi Ramp":        "Eldrazi Temple",
    "Hollow One":          "Hollow One",
    "Jeskai Control":      "Teferi, Time Raveler",
    "Azorius Control":     "Teferi, Hero of Dominaria",
    "Domain Ramp":         "Leyline Binding",
    # Standard
    "Izzet Lessons":       "Gran-Gran",
    "Izzet Cauldron":      "Soul Cauldron",
    "Mono Green Landfall":  "Mightform Harmonizer",
    "Esper Pixie":         "Helpful Pixie",
    "Simic Ouroboroid":    "Ouroboroid",
    "Golgari Midrange":    "Glissa Sunslayer",
    "Sultai Reanimator":   "Reanimation",
    "Gruul Aggro":         "Emberheart Challenger",
    "Jeskai Oculus":       "Oculus",
    "Four-Color Control":  "Teferi, Who Slows the Sunset",
    "Four-Color Overlords": "Zur, Eternal Schemer",
    "Izzet Spellementals": "Spellementals",
    # Pioneer
    "Arclight Phoenix":    "Arclight Phoenix",
    "Rakdos Aggro":        "Bloodtithe Harvester",
    "Jund Sacrifice":      "Cauldron Familiar",
    "Lotus Combo":         "Lotus Field",
    "Enigmatic Incarnation": "Enigmatic Incarnation",
    "Selesnya Company":    "Collected Company",
    # Legacy
    "Dimir Reanimator":    "Reanimate",
    "Dimir Tempo":         "Brainstorm",
    "Cephalid Breakfast":  "Cephalid Illusionist",
    "Sneak And Show":      "Sneak Attack",
    "Death And Taxes":     "Thalia, Guardian of Thraben",
    "Doomsday":            "Doomsday",
    # Pauper
    "Grixis Affinity":     "Myr Enforcer",
    "Mono Blue Faeries":   "Spellstutter Sprite",
    "Selesnya Bogles":     "Slippery Bogle",
}

_CANONICAL_NAMES = {v for v in ALIASES.values() if v}


def register_alias(raw_name, canonical_name):
    """Add a mapping at runtime (affects this process only)."""
    ALIASES[raw_name.lower().strip()] = canonical_name
    _CANONICAL_NAMES.add(canonical_name)


def normalize(raw_name, fuzzy=False, fuzzy_threshold=85,
              card_list=None, format_name=None, knn_confidence=0.6):
    """
    Return the canonical archetype name for raw_name.

    Steps:
      1. Pre-normalize formatting (spacing, hyphens, color abbreviations).
      2. If the result is already a canonical name, return as-is.
      3. Check the ALIASES table (case-insensitive exact match).
      4. If fuzzy=True, try fuzzy matching against canonical names
         (only if score >= fuzzy_threshold).
      5. If card_list is provided, try KNN embedding classifier (Layer 4).
      6. Otherwise return the pre-normalized name.

    fuzzy=False by default — fuzzy matching is only for analysis queries
    where you want to resolve user input, not for the scraper (where
    false positives would silently corrupt data).

    card_list : dict {card_name: quantity} — enables KNN Layer 4 fallback.
                Only used when Layers 1-3 all fail to resolve. Requires
                card embeddings to be downloaded and KNN model to be trained.
    format_name : str — required for KNN (e.g. "modern", "standard").
    knn_confidence : float — minimum KNN prediction confidence (0-1).
    """
    if not raw_name:
        return raw_name

    stripped = pre_normalize(raw_name.strip())

    # Layer 1+2: Already canonical or pre-normalizer resolved it
    if stripped in _CANONICAL_NAMES:
        return stripped

    # Layer 3a: Exact alias match (case-insensitive)
    key = stripped.lower()
    if key in ALIASES:
        mapped = ALIASES[key]
        return mapped if mapped else stripped  # empty alias = keep original (junk label)

    # Layer 3b: Fuzzy match (opt-in)
    if fuzzy and _CANONICAL_NAMES:
        result = fuzz_process.extractOne(
            stripped,
            list(_CANONICAL_NAMES),
            score_cutoff=fuzzy_threshold
        )
        if result:
            return result[0]

    # Layer 4: KNN embedding classifier (opt-in, requires card_list)
    if card_list and format_name:
        try:
            from analysis.knn_classifier import classify_deck
            knn_result = classify_deck(card_list, format_name)
            if knn_result:
                predicted, confidence = knn_result
                if confidence >= knn_confidence:
                    return predicted
        except Exception:
            pass  # KNN unavailable or not trained — silent fallback

    return stripped


# Placeholder labels a source gives an unnamed deck. The classifiers only
# relabel these, and a re-scrape only overwrites a stored label that is one (#73).
JUNK_LABELS = frozenset({"", "Decklist", "All Other Decklists", "Rogue Decklists",
                         "Others", "Other", "Unclassified"})
# Compared case- and whitespace-insensitively (" decklist " is junk too). SQL
# uses this same function via db.database.register_label_functions.
JUNK_FOLDED = frozenset(s.lower() for s in JUNK_LABELS)


def is_junk(label):
    """True for an empty / placeholder deck label, whatever its case or padding."""
    return not label or label.strip().lower() in JUNK_FOLDED


def merge_label(stored, incoming):
    """The label a re-scraped deck should keep (#73): the stored one -- renamed,
    classified or hand-fixed -- canonicalised, unless it is empty or junk, in
    which case the incoming (already canonical) label wins."""
    if is_junk(stored):
        return incoming
    return canonical_label(stored)


def canonical_label(raw, fuzzy=False, fuzzy_threshold=85):
    """normalize() followed to the end of an alias chain (A -> B -> C), so the
    result never depends on the order renames run in. Bounded in case of a
    cycle. This is the one label both the scrapers' write path and the
    retroactive apply_normalization() store (#73)."""
    canonical, seen = raw, set()
    while canonical and canonical not in seen and len(seen) < 10:
        seen.add(canonical)
        nxt = normalize(canonical, fuzzy=fuzzy, fuzzy_threshold=fuzzy_threshold)
        if nxt == canonical:
            break
        canonical = nxt
    return canonical


def normalize_batch(names, fuzzy=False, fuzzy_threshold=85):
    """Normalize a list of names. Returns {raw: canonical}."""
    return {n: normalize(n, fuzzy=fuzzy, fuzzy_threshold=fuzzy_threshold) for n in names}


def build_canonical_list():
    """
    Return a sorted list of all archetype names currently in the active DB.
    Useful for seeding the fuzzy matcher with real data.
    """
    from db.database import get_connection
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT archetype FROM decks WHERE archetype != '' ORDER BY archetype"
        ).fetchall()
    return [r["archetype"] for r in rows]


def _has_table(conn, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                        (name,)).fetchone() is not None


def rename_archetype(conn, old: str, new: str) -> tuple[int, int]:
    """Rename a stored archetype label in `decks` AND `matches` (both seats and
    winner_arch) on `conn`, so they commit together. Returns (deck rows, match
    rows) changed. Quarantined rows in matches_excluded are left as they were,
    so a restore puts them back unchanged (#32)."""
    conn.execute("UPDATE decks SET archetype=? WHERE archetype=?", (new, old))
    decks = conn.execute("SELECT changes()").fetchone()[0]
    matches = 0
    if _has_table(conn, "matches"):
        conn.execute(
            "UPDATE matches SET "
            "player1_arch = CASE WHEN player1_arch=? THEN ? ELSE player1_arch END, "
            "player2_arch = CASE WHEN player2_arch=? THEN ? ELSE player2_arch END, "
            "winner_arch  = CASE WHEN winner_arch=?  THEN ? ELSE winner_arch END "
            "WHERE ? IN (player1_arch, player2_arch, winner_arch)",
            (old, new, old, new, old, new, old))
        matches = conn.execute("SELECT changes()").fetchone()[0]
    return decks, matches


def _stored_label_counts(conn) -> dict:
    """{label: [deck rows, match rows]} over decks and both match seats."""
    counts: dict = {}
    for (name, n) in conn.execute(
            "SELECT archetype, COUNT(*) FROM decks "
            "WHERE archetype IS NOT NULL AND archetype != '' GROUP BY archetype"):
        counts.setdefault(name, [0, 0])[0] = n
    if _has_table(conn, "matches"):
        for (name, n) in conn.execute(
                "SELECT arch, COUNT(*) FROM ("
                " SELECT player1_arch AS arch FROM matches UNION ALL"
                " SELECT player2_arch FROM matches) "
                "WHERE arch IS NOT NULL AND arch != '' GROUP BY arch"):
            counts.setdefault(name, [0, 0])[1] = n
    return counts


def apply_normalization(dry_run=False, fuzzy=False, fuzzy_threshold=85):
    """
    Retroactive migration: rename every stored label that normalize() maps to a
    different canonical name, in decks AND matches (both seats + winner), in
    one transaction (#32). Labels that exist only in matches are included.

    Args:
        dry_run:         Print changes without modifying the DB.
        fuzzy:           Also apply fuzzy matching (higher false-positive risk).
        fuzzy_threshold: Minimum fuzzy score to apply (default 85).

    Returns:
        dict with 'mapped', 'skipped', 'total', 'changes' keys.
    """
    from db.database import get_connection
    with get_connection() as conn:
        counts = _stored_label_counts(conn)
    rows = sorted(counts.items(), key=lambda kv: (-sum(kv[1]), kv[0]))

    changes = []
    skipped = 0
    for raw, (n_decks, n_seats) in rows:
        canonical = canonical_label(raw, fuzzy=fuzzy, fuzzy_threshold=fuzzy_threshold)
        if canonical != raw:
            changes.append((raw, canonical, n_decks, n_seats))
        else:
            skipped += 1

    if not changes:
        print("  No archetype mappings to apply.")
        return {"mapped": 0, "skipped": skipped, "total": len(rows), "changes": []}

    print(f"\n  {'DRY RUN — ' if dry_run else ''}Archetype normalization: "
          f"{len(changes)} mappings, {skipped} already canonical\n")

    for raw, canonical, n_decks, n_seats in changes:
        print(f"  {raw!r:<40} -> {canonical!r}  ({n_decks} decks, {n_seats} match seats)")

    if not dry_run:
        print()
        d_tot = m_tot = 0
        with get_connection() as conn:          # one transaction for both tables
            for raw, canonical, _, _ in changes:
                d, m = rename_archetype(conn, raw, canonical)
                d_tot += d
                m_tot += m
        print(f"  Applied {len(changes)} mappings to active DB "
              f"({d_tot} deck rows, {m_tot} match rows).")
    else:
        print(f"\n  (Dry run — no changes made. Run with --apply to commit.)")
        # Scrapes store canonical labels since #73, so this should trend to zero.
        print(f"  [warn] {len(changes)} labels are not canonical -- new aliases, or a "
              f"writer that skips canonical_label() (#73).")

    return {
        "mapped": len(changes),
        "skipped": skipped,
        "total": len(rows),
        "changes": changes,
    }


def classify_unknown_decks(format_name: str = None, dry_run: bool = True,
                           min_confidence: float = 0.6, limit: int = 500):
    """
    Layer 4 batch: find decks with unrecognized archetype names and
    reclassify them via KNN on card embeddings.

    Only targets decks whose archetype is NOT in the canonical name set
    and was not resolved by Layers 1-3. Requires trained KNN model and
    downloaded card embeddings.

    Args:
        format_name:    restrict to one format (None = all)
        dry_run:        print proposed changes without modifying DB
        min_confidence: minimum KNN confidence to apply (0-1)
        limit:          max decks to process per run

    Returns:
        dict with 'classified', 'skipped', 'total' keys.
    """
    from analysis.card_embeddings import unavailable_reason
    reason = unavailable_reason()
    if reason:
        print(f"  KNN classifier unavailable: {reason}")
        return {"classified": 0, "skipped": 0, "total": 0}

    from analysis.knn_classifier import classify_deck
    from db.database import get_connection

    # Find decks with unrecognized archetypes
    build_canonical_list()
    conn = get_connection()
    try:
        q = """
            SELECT d.id, d.archetype, c.name AS card_name, dc.quantity,
                   e.format
            FROM decks d
            JOIN deck_cards dc ON dc.deck_id = d.id
            JOIN cards c ON c.id = dc.card_id
            JOIN events e ON e.id = d.event_id
            WHERE d.archetype IS NOT NULL AND d.archetype != ''
              AND dc.is_sideboard = 0
        """
        params = []
        from db.formats import format_clause
        _fc, _fp = format_clause(format_name, "e.format")
        q += _fc
        params += _fp
        q += " ORDER BY d.id LIMIT ?"
        params.append(limit * 60)  # ~60 cards per deck

        rows = conn.execute(q, params).fetchall()
    finally:
        conn.close()

    # Group into decklists, filter to unrecognized archetypes
    from collections import defaultdict
    deck_cards: dict[int, dict] = defaultdict(dict)
    deck_info: dict[int, dict] = {}
    for r in rows:
        did = r["id"]
        deck_cards[did][r["card_name"]] = r["quantity"]
        if did not in deck_info:
            arch = r["archetype"]
            # Skip if already canonical
            if arch in _CANONICAL_NAMES or pre_normalize(arch) in _CANONICAL_NAMES:
                continue
            # Skip if alias resolves it
            if arch.lower() in ALIASES:
                continue
            deck_info[did] = {"archetype": arch, "format": r["format"]}

    # Classify unrecognized decks
    changes = []
    skipped = 0
    seen_archs: dict[str, str] = {}  # cache: old_name → new_name

    for did, info in list(deck_info.items())[:limit]:
        old_arch = info["archetype"]
        fmt = info["format"]

        # Cache: if we already classified this archetype name, reuse
        if old_arch in seen_archs:
            if seen_archs[old_arch]:
                changes.append((did, old_arch, seen_archs[old_arch]))
            else:
                skipped += 1
            continue

        cards = deck_cards.get(did, {})
        if not cards:
            skipped += 1
            seen_archs[old_arch] = None
            continue

        result = classify_deck(cards, fmt)
        if result:
            predicted, confidence = result
            if confidence >= min_confidence and predicted != old_arch:
                changes.append((did, old_arch, predicted))
                seen_archs[old_arch] = predicted
                continue

        skipped += 1
        seen_archs[old_arch] = None

    if not changes:
        print("  No reclassifications found.")
        return {"classified": 0, "skipped": skipped, "total": len(deck_info)}

    # Deduplicate: group by old archetype name
    arch_changes: dict[str, str] = {}
    for _, old, new in changes:
        arch_changes[old] = new

    print(f"\n  {'DRY RUN — ' if dry_run else ''}KNN Reclassification: "
          f"{len(arch_changes)} archetype names to remap\n")
    for old, new in sorted(arch_changes.items()):
        count = sum(1 for _, o, _ in changes if o == old)
        print(f"  {old!r:<40} -> {new!r}  ({count} decks)")

    if not dry_run:
        with get_connection() as conn:          # decks + matches together (#32)
            for old, new in arch_changes.items():
                rename_archetype(conn, old, new)
        print(f"\n  Applied {len(arch_changes)} reclassifications.")

    return {
        "classified": len(arch_changes),
        "skipped": skipped,
        "total": len(deck_info),
    }


def suggest_aliases(threshold=80):
    """
    Scan the DB for archetype names that are likely duplicates.
    Groups names by fuzzy similarity and returns suggestions.
    Returns list of (canonical_candidate, [similar_names], max_score).
    Useful for discovering new aliases to add to the table.
    """
    names = build_canonical_list()
    if len(names) < 2:
        return []

    visited  = set()
    groups   = []

    for name in names:
        if name in visited:
            continue
        matches = fuzz_process.extract(name, names, limit=10)
        similar = [
            m[0] for m in matches
            if m[1] >= threshold and m[0] != name and m[0] not in visited
        ]
        if similar:
            all_in_group = [name] + similar
            visited.update(all_in_group)
            groups.append((name, similar, max(m[1] for m in matches if m[0] in similar)))

    return sorted(groups, key=lambda g: -g[2])


# ---------------------------------------------------------------------------
# Card-similarity duplicate detection
# ---------------------------------------------------------------------------

def _get_core_cards(conn, archetype: str, format_name: str,
                    min_inclusion: float = 0.10) -> set:
    """
    Return the set of mainboard card names that appear in at least
    min_inclusion fraction of this archetype's decks in the given format.
    """
    total_row = conn.execute("""
        SELECT COUNT(DISTINCT d.id) AS cnt
        FROM decks d
        JOIN events e ON e.id = d.event_id
        WHERE lower(d.archetype) = lower(?) AND lower(e.format) = lower(?)
    """, (archetype, format_name)).fetchone()
    total = total_row["cnt"] if total_row else 0
    if total == 0:
        return set()

    card_rows = conn.execute("""
        SELECT c.name, COUNT(DISTINCT d.id) AS appearances
        FROM decks d
        JOIN events e ON e.id = d.event_id
        JOIN deck_cards dc ON dc.deck_id = d.id
        JOIN cards c ON c.id = dc.card_id
        WHERE lower(d.archetype) = lower(?)
          AND lower(e.format) = lower(?)
          AND dc.is_sideboard = 0
        GROUP BY c.name
        HAVING CAST(appearances AS REAL) / ? >= ?
    """, (archetype, format_name, total, min_inclusion)).fetchall()

    return {r["name"] for r in card_rows}


def find_card_based_duplicates(
    format_name: str = "standard",
    name_threshold: int = 60,
    card_overlap: float = 0.67,
    min_decks: int = 3,
) -> list:
    """
    Find archetype pairs that are likely the same deck under different names.

    An archetype pair is flagged when BOTH conditions are true:
      1. Their names have a fuzzy similarity score >= name_threshold
      2. shared_cards / max(|core_a|, |core_b|) >= card_overlap

    The default card_overlap of 0.67 approximates "50 of 75 cards in common".
    Core sets are computed at 10% inclusion (cards in >=10% of that archetype's
    decklists), matching the same threshold used in archetype detail views.

    Args:
        format_name:     Format to search in.
        name_threshold:  Minimum thefuzz name similarity score (0-100).
        card_overlap:    Minimum ratio of shared cards (0.0-1.0, default 0.67).
        min_decks:       Ignore archetypes with fewer than this many decks.

    Returns:
        List of dicts, sorted by card overlap descending:
        {
            "arch_a":        str,
            "arch_b":        str,
            "name_score":    int,
            "shared_cards":  int,
            "cards_a":       int,   # size of arch_a's core set
            "cards_b":       int,   # size of arch_b's core set
            "shared_names":  set,   # the actual overlapping card names
            "suggestion":    str,   # recommended canonical name
        }
    """
    from db.database import get_connection

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT d.archetype, COUNT(DISTINCT d.id) AS cnt
            FROM decks d
            JOIN events e ON e.id = d.event_id
            WHERE lower(e.format) = lower(?)
              AND d.archetype IS NOT NULL AND d.archetype != ''
            GROUP BY d.archetype
            HAVING cnt >= ?
            ORDER BY cnt DESC
        """, (format_name, min_decks)).fetchall()

    archetypes = [r["archetype"] for r in rows]
    if len(archetypes) < 2:
        return []

    # Step 1: find name-similar pairs (fast, no DB needed)
    candidate_pairs = []
    checked = set()
    for i, arch_a in enumerate(archetypes):
        for arch_b in archetypes[i + 1:]:
            key = (min(arch_a, arch_b), max(arch_a, arch_b))
            if key in checked:
                continue
            checked.add(key)
            from thefuzz import fuzz
            score = fuzz.token_sort_ratio(arch_a.lower(), arch_b.lower())
            if score >= name_threshold:
                candidate_pairs.append((arch_a, arch_b, score))

    if not candidate_pairs:
        return []

    # Step 2: load card sets only for candidate archetypes
    needed = {arch for pair in candidate_pairs for arch in pair[:2]}
    with get_connection() as conn:
        core_cache = {
            arch: _get_core_cards(conn, arch, format_name)
            for arch in needed
        }

    # Step 3: compute card overlap for each candidate pair
    results = []
    for arch_a, arch_b, name_score in candidate_pairs:
        core_a = core_cache.get(arch_a, set())
        core_b = core_cache.get(arch_b, set())
        if not core_a or not core_b:
            continue
        shared = core_a & core_b
        ratio = len(shared) / max(len(core_a), len(core_b)) if (core_a and core_b) else 0
        if ratio >= card_overlap:
            # Pick the canonical suggestion: prefer the name that is longer /
            # more descriptive, or whichever already exists in the alias table.
            norm_a = normalize(arch_a)
            norm_b = normalize(arch_b)
            if norm_a != arch_a:
                suggestion = norm_a
            elif norm_b != arch_b:
                suggestion = norm_b
            else:
                # Pick the more common one (first in list = higher deck count)
                suggestion = arch_a
            results.append({
                "arch_a":        arch_a,
                "arch_b":        arch_b,
                "name_score":    name_score,
                "shared_cards":  len(shared),
                "overlap_ratio": round(ratio, 2),
                "cards_a":       len(core_a),
                "cards_b":       len(core_b),
                "shared_names":  shared,
                "suggestion":    suggestion,
            })

    return sorted(results, key=lambda r: -r["shared_cards"])


def merge_archetypes(keep: str, remove: str) -> int:
    """
    Rename archetype `remove` to `keep` in the active DB: decks and matches
    (both seats + winner) in one transaction (#32). Returns the number of
    deck rows updated (match rows are updated too).
    """
    from db.database import get_connection
    with get_connection() as conn:
        decks, _ = rename_archetype(conn, remove, keep)
    return decks


if __name__ == "__main__":
    import argparse
    import sys
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Apply archetype alias normalization to existing DB records"
    )
    parser.add_argument("--apply", action="store_true",
                        help="Commit changes to the DB (default is dry run)")
    parser.add_argument("--fuzzy", action="store_true",
                        help="Also apply fuzzy matching (higher false-positive risk)")
    parser.add_argument("--fuzzy-threshold", type=int, default=85,
                        help="Fuzzy score cutoff 0-100 (default 85)")
    parser.add_argument("--card-similarity", action="store_true",
                        help="Find duplicates by name similarity + card overlap and "
                             "prompt to merge interactively")
    parser.add_argument("--format", default="standard",
                        help="Format for --card-similarity (default: standard)")
    parser.add_argument("--name-threshold", type=int, default=60,
                        help="Min name fuzzy score for --card-similarity (default 60)")
    parser.add_argument("--card-overlap", type=float, default=0.67,
                        help="Min card overlap ratio 0-1 for --card-similarity (default 0.67 ≈ 50/75)")
    parser.add_argument("--pre-normalize", action="store_true",
                        help="Show how pre_normalize() would reformat all DB archetype names")
    args = parser.parse_args()

    if args.pre_normalize:
        names = build_canonical_list()
        changes = [(n, pre_normalize(n)) for n in names if pre_normalize(n) != n]
        if not changes:
            print("No formatting changes needed.")
        else:
            print(f"{len(changes)} names would be reformatted:\n")
            for raw, fixed in changes:
                print(f"  {raw!r:<45} -> {fixed!r}")
        sys.exit(0)

    if args.card_similarity:
        print(f"Scanning {args.format} for card-based duplicates "
              f"(name>={args.name_threshold}, overlap>={args.card_overlap})…\n")
        dupes = find_card_based_duplicates(
            format_name=args.format,
            name_threshold=args.name_threshold,
            card_overlap=args.card_overlap,
        )
        if not dupes:
            print("No duplicate pairs found with those thresholds.")
            sys.exit(0)

        print(f"Found {len(dupes)} potential duplicate pair(s):\n")
        merged = 0
        for i, d in enumerate(dupes, 1):
            print(f"  [{i}/{len(dupes)}]")
            print(f"    A: {d['arch_a']!r}  ({d['cards_a']} core cards)")
            print(f"    B: {d['arch_b']!r}  ({d['cards_b']} core cards)")
            print(f"    Name similarity : {d['name_score']}/100")
            print(f"    Card overlap    : {d['shared_cards']} cards  ({d['overlap_ratio']*100:.0f}%)")
            sample = sorted(d['shared_names'])[:8]
            print(f"    Sample overlap  : {', '.join(sample)}"
                  + (" …" if len(d['shared_names']) > 8 else ""))
            print(f"    Suggested name  : {d['suggestion']!r}")
            if args.apply:
                ans = input("    Merge? [y/N/custom name]: ").strip()
                if ans.lower() == "y":
                    keep = d["suggestion"]
                    remove = d["arch_b"] if keep == d["arch_a"] else d["arch_a"]
                    n = merge_archetypes(keep, remove)
                    print(f"    -> Merged {n} decks from {remove!r} into {keep!r}")
                    merged += 1
                elif ans and ans.lower() != "n":
                    # User typed a custom canonical name
                    keep = ans.strip()
                    for remove in (d["arch_a"], d["arch_b"]):
                        if remove != keep:
                            n = merge_archetypes(keep, remove)
                            print(f"    -> Renamed {n} decks: {remove!r} -> {keep!r}")
                    merged += 1
                else:
                    print("    Skipped.")
            print()
        if args.apply:
            print(f"Done. {merged}/{len(dupes)} pairs merged.")
        else:
            print("Dry run — pass --apply to merge interactively.")
        sys.exit(0)

    apply_normalization(
        dry_run=not args.apply,
        fuzzy=args.fuzzy,
        fuzzy_threshold=args.fuzzy_threshold,
    )
