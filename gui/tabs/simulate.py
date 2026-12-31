"""
Tab — Simulate
Runs mtg-sim goldfish simulations for a chosen archetype.

mtg-sim is an optional sibling repo. This tab discovers it via:
  1. $MTG_SIM_PATH environment variable, if set
  2. ../mtg-sim relative to this analyzer's repo root (sibling clone)

If neither is available, the tab still loads but the Run button reports
a helpful install message instead of crashing.
"""
import importlib
import os
import sys
from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QSpinBox, QCheckBox, QTextEdit, QPlainTextEdit,
    QProgressBar, QSplitter,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication

import gui.theme as theme
from gui.worker_threads import DataLoadWorker


# Discover mtg-sim: env var first, then sibling clone
_MTG_SIM_PATH = os.environ.get("MTG_SIM_PATH") or str(
    Path(__file__).resolve().parent.parent.parent.parent / "mtg-sim"
)


# Manual overrides for archetypes whose match file doesn't follow the
# <name>_match.py convention (e.g., Dimir Murktide -> murktide_match.py).
# Key is the goldfish module name (without 'apl.' prefix).
_OVERRIDES = {
    "dimir_murktide": {
        "match_module": "apl.murktide_match",
        "match_class":  "MurktideMatchAPL",
    },
}

# Module names to skip during discovery — base classes and utilities.
_DISCOVERY_SKIP = {
    "__init__", "base_apl", "match_apl", "sb_mixin", "sb_plans",
    "mulligan", "auto_apl", "generic_apl", "playbook_parser",
}


_ACRONYMS = {"uw", "ub", "ur", "ug", "wb", "wr", "wg", "br", "bg", "rg",
             "wub", "wug", "wbg", "wbr", "wrg", "ubg", "ubr", "urg",
             "brg", "bug", "bant", "naya", "jund", "grixis", "esper"}


def _label_from_base(base: str, format_name: str) -> str:
    """Title-case the module name, preserving MTG color acronyms as upper."""
    def _fmt(w):
        if w.lower() in _ACRONYMS and len(w) <= 3:
            return w.upper()
        return w.capitalize()
    label = " ".join(_fmt(w) for w in base.split("_"))
    return f"{label} ({format_name.capitalize()})"


def _discover_archetypes_modern() -> list:
    """Scan mtg-sim/apl/ for Modern archetypes with goldfish + match APL + deck."""
    import re

    if not os.path.isdir(_MTG_SIM_PATH):
        return []
    apl_dir = os.path.join(_MTG_SIM_PATH, "apl")
    if not os.path.isdir(apl_dir):
        return []

    cls_re = re.compile(r"^class\s+([A-Z][A-Za-z0-9]*APL)\s*\(", re.MULTILINE)
    rows = []

    for fname in sorted(os.listdir(apl_dir)):
        if not fname.endswith(".py"):
            continue
        base = fname[:-3]
        if base in _DISCOVERY_SKIP:
            continue
        if base.endswith("_match") or "_grind_" in base or base.endswith("_standard_match"):
            continue

        with open(os.path.join(apl_dir, fname), "r", encoding="utf-8", errors="ignore") as f:
            src = f.read()
        gcls_match = cls_re.search(src)
        if not gcls_match:
            continue
        goldfish_class = gcls_match.group(1)

        override = _OVERRIDES.get(base, {})
        match_module = override.get("match_module") or f"apl.{base}_match"
        match_class = override.get("match_class")
        if not match_class:
            match_path = os.path.join(apl_dir, f"{base}_match.py")
            if not os.path.isfile(match_path):
                continue
            with open(match_path, "r", encoding="utf-8", errors="ignore") as f:
                msrc = f.read()
            mcls_match = re.search(r"^class\s+([A-Z][A-Za-z0-9]*MatchAPL)\s*\(",
                                   msrc, re.MULTILINE)
            if not mcls_match:
                continue
            match_class = mcls_match.group(1)
        else:
            override_path = os.path.join(_MTG_SIM_PATH,
                                         match_module.replace(".", os.sep) + ".py")
            if not os.path.isfile(override_path):
                continue

        deck_rel = f"decks/{base}_modern.txt"
        if not os.path.isfile(os.path.join(_MTG_SIM_PATH, deck_rel)):
            continue

        rows.append((
            _label_from_base(base, "modern"),
            f"apl.{base}", goldfish_class,
            match_module, match_class, deck_rel,
        ))

    return rows


def _discover_archetypes_standard() -> list:
    """Scan mtg-sim/apl/ for Standard archetypes.

    Standard archetypes ship as *_standard_match.py with a matching
    *_standard.txt deck. A goldfish variant is optional: if
    apl/<base>.py exists, declares itself Standard in the module
    docstring, and defines a non-Match APL class, we wire it in so
    Goldfish mode works for that archetype.
    """
    import re

    if not os.path.isdir(_MTG_SIM_PATH):
        return []
    apl_dir = os.path.join(_MTG_SIM_PATH, "apl")
    if not os.path.isdir(apl_dir):
        return []

    mcls_re = re.compile(r"^class\s+([A-Z][A-Za-z0-9]*StandardMatchAPL)\s*\(",
                          re.MULTILINE)
    gcls_re = re.compile(r"^class\s+([A-Z][A-Za-z0-9]*APL)\s*\(", re.MULTILINE)
    rows = []

    for fname in sorted(os.listdir(apl_dir)):
        if not fname.endswith("_standard_match.py"):
            continue
        base = fname[:-len("_standard_match.py")]
        if base in _DISCOVERY_SKIP:
            continue

        with open(os.path.join(apl_dir, fname), "r", encoding="utf-8", errors="ignore") as f:
            src = f.read()
        m = mcls_re.search(src)
        if not m:
            continue
        match_class = m.group(1)

        deck_rel = f"decks/{base}_standard.txt"
        if not os.path.isfile(os.path.join(_MTG_SIM_PATH, deck_rel)):
            continue

        # Optional goldfish APL. Two conventions checked in order:
        #   1. apl/<base>_standard.py  — format-specific, no ambiguity
        #   2. apl/<base>.py           — legacy, must self-declare Standard
        #                                in the module docstring to be claimed
        goldfish_module = None
        goldfish_class = None
        for candidate_base, verify_docstring in (
            (f"{base}_standard", False),
            (base, True),
        ):
            goldfish_path = os.path.join(apl_dir, f"{candidate_base}.py")
            if not os.path.isfile(goldfish_path):
                continue
            with open(goldfish_path, "r", encoding="utf-8", errors="ignore") as gf:
                gsrc = gf.read()
            # Only claim legacy <base>.py if its docstring self-identifies
            # as Standard — otherwise a collision like mono_red_aggro.py
            # (which is Modern Burn) would bind to the wrong format.
            if verify_docstring and "(Standard)" not in gsrc[:500]:
                continue
            gm = gcls_re.search(gsrc)
            if gm:
                goldfish_module = f"apl.{candidate_base}"
                goldfish_class = gm.group(1)
                break

        rows.append((
            _label_from_base(base, "standard"),
            goldfish_module, goldfish_class,
            f"apl.{base}_standard_match", match_class, deck_rel,
        ))

    return rows


def _discover_archetypes(format_name: str = "modern") -> list:
    """Combined discovery. Kept for backwards-compat with earlier callers."""
    if format_name == "modern":
        rows = _discover_archetypes_modern()
    elif format_name == "standard":
        rows = _discover_archetypes_standard()
    else:
        rows = []
    return sorted(rows, key=lambda r: r[0])


# Fallback registry if discovery fails or finds nothing — ensures the tab
# works out of the box on a fresh mtg-sim clone matching the original 6.
_FALLBACK_ARCHETYPES = [
    ("Amulet Titan (Modern)",   "apl.amulet_titan",   "AmuletTitanAPL",  "apl.amulet_titan_match",  "AmuletTitanMatchAPL",  "decks/amulet_titan_modern.txt"),
    ("Boros Energy (Modern)",   "apl.boros_energy",   "BorosEnergyAPL",  "apl.boros_energy_match",  "BorosEnergyMatchAPL",  "decks/boros_energy_modern.txt"),
    ("Humans (Modern)",         "apl.humans",         "HumansAPL",       "apl.humans_match",        "HumansMatchAPL",       "decks/humans_modern.txt"),
    ("Dimir Murktide (Modern)", "apl.dimir_murktide", "MurktideAPL",     "apl.murktide_match",      "MurktideMatchAPL",     "decks/dimir_murktide_modern.txt"),
    ("Eldrazi Tron (Modern)",   "apl.eldrazi_tron",   "EldraziTronAPL",  "apl.eldrazi_tron_match",  "EldraziTronMatchAPL",  "decks/eldrazi_tron_modern.txt"),
    ("Domain Zoo (Modern)",     "apl.domain_zoo",     "DomainZooAPL",    "apl.domain_zoo_match",    "DomainZooMatchAPL",    "decks/domain_zoo_modern.txt"),
]

# Build the registry at module load. Combine Modern + Standard discovery
# results. Modern archetypes have goldfish + match APLs; Standard
# archetypes are match-only (goldfish slots are None in the tuple).
# Fall back to hardcoded Modern set if discovery fails entirely.
_discovered_modern = _discover_archetypes_modern()
_discovered_standard = _discover_archetypes_standard()
_discovered_combined = sorted(
    _discovered_modern + _discovered_standard, key=lambda r: r[0]
)
_ARCHETYPES = (_discovered_combined
               if len(_discovered_combined) >= 3
               else _FALLBACK_ARCHETYPES)


def _check_mtg_sim_available():
    """Return (ok, msg). On ok, ensure mtg-sim is on sys.path."""
    if not os.path.isdir(_MTG_SIM_PATH):
        return False, (
            f"mtg-sim not found at {_MTG_SIM_PATH}\n\n"
            f"Set the MTG_SIM_PATH environment variable to your mtg-sim clone, "
            f"or clone it at {_MTG_SIM_PATH}:\n\n"
            f"    git clone https://github.com/Zuxas/mtg-sim.git {_MTG_SIM_PATH}"
        )
    abs_path = os.path.abspath(_MTG_SIM_PATH)
    if abs_path not in sys.path:
        sys.path.insert(0, abs_path)
    return True, ""


def _run_goldfish(apl_module: str, apl_class: str, deck_file: str,
                  n_games: int, on_play: bool, deck_text: str = "") -> dict:
    """Worker-thread callable. Runs N goldfish sims, returns results dict.

    If deck_text is non-empty, loads from the pasted text instead of deck_file.
    """
    ok, msg = _check_mtg_sim_available()
    if not ok:
        raise RuntimeError(msg)

    # Deferred imports — only touch mtg-sim internals once the path check passes.
    from data.deck import load_deck_from_file, load_deck_from_text
    from engine.runner import run_simulation

    mod = importlib.import_module(apl_module)
    apl_cls = getattr(mod, apl_class)
    apl = apl_cls()

    if deck_text.strip():
        main_deck, _sb = load_deck_from_text(deck_text)
    else:
        deck_path = os.path.join(_MTG_SIM_PATH, deck_file)
        main_deck, _sb = load_deck_from_file(deck_path)

    results = run_simulation(
        apl=apl, mainboard=main_deck, n=n_games, on_play=on_play,
    )
    data = results.to_dict()
    data["mode"] = "goldfish"
    return data


def _strip_format_suffix(s: str) -> str:
    """Drop '(Modern)'/(Standard)/etc. trailing format tag from a sim label."""
    for suf in (" (Modern)", " (Standard)", " (Pioneer)", " (Legacy)", " (Pauper)"):
        if s.endswith(suf):
            return s[:-len(suf)].strip()
    return s.strip()


def _format_of(label: str) -> str:
    """Return 'modern'/'standard'/etc. based on the label's trailing tag."""
    for fmt in ("Modern", "Standard", "Pioneer", "Legacy", "Pauper"):
        if label.endswith(f" ({fmt})"):
            return fmt.lower()
    return "modern"


def _lookup_real_matchup(a_label: str, b_label: str, format_name: str = None,
                         min_matches: int = 10) -> dict:
    """Look up real-match win rate for A vs B from the analyzer's scraped DB.

    Returns {'real_a_wr': float|None, 'sample_size': int}. If no data exists
    for the pairing (or the normalizer can't match the archetype name),
    real_a_wr is None and sample_size is 0. Silently returns empty on any
    exception — the overlay is opt-in, not load-bearing.
    """
    try:
        from analysis.win_rates import get_real_matchup_winrates
        from analysis.archetypes import normalize as norm_arch

        fmt = format_name or _format_of(a_label)
        a_arch = norm_arch(_strip_format_suffix(a_label))
        b_arch = norm_arch(_strip_format_suffix(b_label))
        real = get_real_matchup_winrates(fmt, min_matches=min_matches)

        # Canonical ordering is alphabetical; query both directions
        if a_arch in real and b_arch in real[a_arch]:
            entry = real[a_arch][b_arch]
            return {"real_a_wr": entry["win_rate"], "sample_size": entry["total"]}
        if b_arch in real and a_arch in real[b_arch]:
            entry = real[b_arch][a_arch]
            return {"real_a_wr": 1.0 - entry["win_rate"], "sample_size": entry["total"]}
    except Exception:
        pass
    return {"real_a_wr": None, "sample_size": 0}


def _lookup_personal_matchup(a_label: str, b_label: str,
                             format_name: str = None) -> dict:
    """Look up the user's personal W/L record for A vs B from the match_log table.

    Returns {'personal_wr': float|None, 'total': int, 'wins': int, 'losses': int}.
    Matches by archetype name (normalized) on my_deck + opp_deck.
    """
    try:
        from db.match_log import get_matchup_stats
        from analysis.archetypes import normalize as norm_arch

        fmt = format_name or _format_of(a_label)
        a_arch = norm_arch(_strip_format_suffix(a_label))
        b_arch = norm_arch(_strip_format_suffix(b_label))

        from analysis.tournament import stats_by_archetype
        stats = stats_by_archetype(get_matchup_stats(a_arch, format_name=fmt))
        # stats shape: {normalised opp, lower-case: {'wr', 'total', 'wins', 'losses', ...}}
        if b_arch.lower() in stats:
            entry = stats[b_arch.lower()]
            return {"personal_wr": entry.get("wr"),
                    "total": entry.get("total", 0),
                    "wins": entry.get("wins", 0),
                    "losses": entry.get("losses", 0)}
    except Exception:
        pass
    return {"personal_wr": None, "total": 0, "wins": 0, "losses": 0}


def _run_field_gauntlet(
    a_label: str, a_match_module: str, a_match_class: str, a_deck_file: str,
    field_entries: list,   # list of _ARCHETYPES tuples (the opponents)
    n_per_matchup: int,
    top_n: int = 0,        # 0 = all same-format entries; >0 = top-N by meta share
) -> dict:
    """Run A vs archetypes in field_entries, weighted by meta share.

    If top_n > 0, filter field_entries to the top N by scraped meta share
    (plus any entry whose share is unknown but is in the registry — we
    keep those with zero weight so the expected WR calc ignores them but
    the per-matchup table still shows 'not in scraped meta').

    Returns a results dict with:
      - per_matchup: [{opp_label, sim_wr, meta_share, appearances}, ...]
      - expected_field_wr: weighted WR (float 0-1) over sim-covered archetypes
      - coverage_meta_share: total meta share covered by the sim (0-1)
      - total_matches: n_per_matchup * len(field_entries)
      - elapsed_sec
      - top_n: top_n value used (echoed for display)
    """
    ok, msg = _check_mtg_sim_available()
    if not ok:
        raise RuntimeError(msg)

    import time
    from data.deck import load_deck_from_file
    from engine.match_engine import run_match_set
    from analysis.win_rates import get_meta_standings
    from analysis.archetypes import normalize as norm_arch

    fmt = _format_of(a_label)
    # Only match opponents in the same format as A — mixing Modern and
    # Standard in a field gauntlet is incoherent.
    field_entries = [e for e in field_entries if _format_of(e[0]) == fmt]

    # Build a name -> meta_share lookup from the current DB
    meta_share_by_arch = {}
    appearances_by_arch = {}
    try:
        standings = get_meta_standings(format_name=fmt, top=100)
        for row in standings:
            key = norm_arch(row.get("archetype", "") or "").lower()
            if key:
                meta_share_by_arch[key] = row.get("meta_share", 0.0)
                appearances_by_arch[key] = row.get("appearances", 0)
    except Exception:
        pass

    # Top-N filter: keep entries whose meta share ranks in the top N.
    # Archetypes with no scraped share get share=0 and are ranked below
    # known entries; they only survive if the registry has fewer than N
    # known-meta entries in this format.
    if top_n and top_n > 0 and len(field_entries) > top_n:
        def _share(entry):
            key = norm_arch(_strip_format_suffix(entry[0])).lower()
            return meta_share_by_arch.get(key, 0.0)
        field_entries = sorted(field_entries, key=_share, reverse=True)[:top_n]

    # Our side
    a_mod = importlib.import_module(a_match_module)
    apl_a_factory = getattr(a_mod, a_match_class)
    a_deck, _ = load_deck_from_file(os.path.join(_MTG_SIM_PATH, a_deck_file))

    t0 = time.perf_counter()
    per_matchup = []

    for entry in field_entries:
        opp_label, _g_mod, _g_cls, m_mod, m_cls, opp_deck_file = entry
        if opp_label == a_label:
            continue  # skip self-matchup

        opp_mod = importlib.import_module(m_mod)
        apl_b = getattr(opp_mod, m_cls)()
        apl_a = apl_a_factory()  # fresh instance per matchup
        apl_a.name = a_label
        apl_b.name = opp_label

        opp_deck, _ = load_deck_from_file(os.path.join(_MTG_SIM_PATH, opp_deck_file))
        results = run_match_set(apl_a, a_deck, apl_b, opp_deck,
                                n=n_per_matchup, mix_play_draw=True, seed=42)
        sim_wr = results.win_rate_a()

        # Strip '(Modern)' from opp_label for the meta-share lookup
        opp_bare = opp_label
        for suf in (" (Modern)", " (Standard)", " (Pioneer)", " (Legacy)"):
            if opp_bare.endswith(suf):
                opp_bare = opp_bare[:-len(suf)].strip()
                break
        opp_key = norm_arch(opp_bare).lower()
        meta_share = meta_share_by_arch.get(opp_key, 0.0)
        appearances = appearances_by_arch.get(opp_key, 0)

        per_matchup.append({
            "opp_label": opp_label,
            "sim_wr": sim_wr,
            "meta_share": meta_share,
            "appearances": appearances,
        })

    # Weighted expected field WR (weights re-normalized over covered opponents)
    total_weight = sum(m["meta_share"] for m in per_matchup)
    if total_weight > 0:
        expected_wr = sum(m["sim_wr"] * m["meta_share"]
                          for m in per_matchup) / total_weight
    else:
        # No meta-share data available — fall back to uniform average
        expected_wr = (sum(m["sim_wr"] for m in per_matchup) / len(per_matchup)
                       if per_matchup else 0.0)

    elapsed = time.perf_counter() - t0

    return {
        "mode": "field_gauntlet",
        "a_label": a_label,
        "n_per_matchup": n_per_matchup,
        "per_matchup": per_matchup,
        "expected_field_wr": expected_wr,
        "coverage_meta_share": total_weight,
        "total_matches": n_per_matchup * len(per_matchup),
        "elapsed_sec": round(elapsed, 3),
        "top_n": top_n,
    }


def _run_matchup(
    a_label: str, a_match_module: str, a_match_class: str, a_deck_file: str,
    b_label: str, b_match_module: str, b_match_class: str, b_deck_file: str,
    n_games: int,
) -> dict:
    """Worker-thread callable. Runs N matches A-vs-B (mixed play/draw), returns results dict."""
    ok, msg = _check_mtg_sim_available()
    if not ok:
        raise RuntimeError(msg)

    import time
    from data.deck import load_deck_from_file
    from engine.match_engine import run_match_set

    a_mod = importlib.import_module(a_match_module)
    b_mod = importlib.import_module(b_match_module)
    apl_a = getattr(a_mod, a_match_class)()
    apl_b = getattr(b_mod, b_match_class)()
    apl_a.name = a_label
    apl_b.name = b_label

    a_deck, _ = load_deck_from_file(os.path.join(_MTG_SIM_PATH, a_deck_file))
    b_deck, _ = load_deck_from_file(os.path.join(_MTG_SIM_PATH, b_deck_file))

    t0 = time.perf_counter()
    results = run_match_set(apl_a, a_deck, apl_b, b_deck, n=n_games, mix_play_draw=True, seed=42)
    elapsed = time.perf_counter() - t0

    # Aggregate per-game winner stats: hand sizes + which cards appeared.
    # Per-game MatchResult objects are in results.results.
    from collections import Counter
    winner_hand_sizes = []
    a_inclusion = Counter()   # card name -> # of winning A-hands it was in
    b_inclusion = Counter()   # same for B
    a_wins_with_hand = 0
    b_wins_with_hand = 0
    for r in getattr(results, "results", []) or []:
        if r.winner == "a":
            winner_hand_sizes.append(7 - r.mulligans_a)
            hand = getattr(r, "hand_a", []) or []
            if hand:
                a_wins_with_hand += 1
                for name in set(hand):
                    a_inclusion[name] += 1
        elif r.winner == "b":
            winner_hand_sizes.append(7 - r.mulligans_b)
            hand = getattr(r, "hand_b", []) or []
            if hand:
                b_wins_with_hand += 1
                for name in set(hand):
                    b_inclusion[name] += 1

    avg_winner_hand = (round(sum(winner_hand_sizes) / len(winner_hand_sizes), 2)
                       if winner_hand_sizes else 7.0)
    pct_winner_kept_7 = (round(sum(1 for h in winner_hand_sizes if h == 7)
                               / len(winner_hand_sizes) * 100, 1)
                         if winner_hand_sizes else 100.0)

    def _top_cards(counter: Counter, denom: int, n: int = 12):
        if not denom:
            return []
        return [{"name": name, "pct": round(c / denom * 100, 1)}
                for name, c in counter.most_common(n)]

    a_winner_hand_top = _top_cards(a_inclusion, a_wins_with_hand)
    b_winner_hand_top = _top_cards(b_inclusion, b_wins_with_hand)

    # Calibration overlay: community real-match WR + user's personal record
    fmt = _format_of(a_label)
    real = _lookup_real_matchup(a_label, b_label, format_name=fmt)
    personal = _lookup_personal_matchup(a_label, b_label, format_name=fmt)

    return {
        "mode": "matchup",
        "a_label": a_label,
        "b_label": b_label,
        "n_games": results.n_games,
        "a_wins": results.a_wins,
        "b_wins": results.b_wins,
        "a_win_pct": results.win_pct_a(),
        "avg_turns": round(results.avg_turns, 2) if results.avg_turns else 0,
        "avg_winner_hand": avg_winner_hand,
        "pct_winner_kept_7": pct_winner_kept_7,
        "a_winner_hand_top": a_winner_hand_top,
        "b_winner_hand_top": b_winner_hand_top,
        "a_wins_with_hand": a_wins_with_hand,
        "b_wins_with_hand": b_wins_with_hand,
        "kill_distribution": results.kill_turn_distribution(),
        "elapsed_sec": round(elapsed, 3),
        "real_a_wr": real["real_a_wr"],
        "real_sample_size": real["sample_size"],
        "personal_wr": personal["personal_wr"],
        "personal_total": personal["total"],
        "personal_wins": personal["wins"],
        "personal_losses": personal["losses"],
    }


def margin_pts(pct: float, n: int):
    """Half-width of the 95% range of a simulated win rate, in points (None for n <= 0).
    53% from 200 games is +-6.9: a second run can land anywhere in that range."""
    if not n or n <= 0:
        return None
    p = min(max(pct / 100.0, 0.0), 1.0)
    return round(196.0 * (p * (1 - p) / n) ** 0.5, 1)


def sim_vs_real_text(a: str, sim_pct: float, n: int, real_pct: float, sample: int) -> str:
    """One line comparing the sim to recorded results, honest about both sample sizes."""
    from analysis.tournament import SMALL_SAMPLE
    delta = round(sim_pct - real_pct, 1)
    head = f"{'+' if delta >= 0 else ''}{delta} pts"
    if sample < SMALL_SAMPLE:
        return f"{head} - only {sample} real matches: too few to judge the sim"
    noise = (margin_pts(sim_pct, n) or 0) + (margin_pts(real_pct, sample) or 0)
    if abs(delta) <= noise:
        return f"{head} - inside the noise of the two samples (+-{noise:.1f}): no disagreement shown"
    return f"{head} - sim {'over' if delta > 0 else 'under'}-predicts {a} (beyond the +-{noise:.1f} noise)"


def mismodel_record(label: str):
    """mtg-sim's own record of a matchup it is known to model wrong (its
    mismodeled_matchups.py, read only), or None. Never raises: no sim, no note."""
    try:
        import importlib.util
        path = os.path.join(_MTG_SIM_PATH, "mismodeled_matchups.py")
        spec = importlib.util.spec_from_file_location("_mtg_sim_mismodeled", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        name = label.rsplit(" (", 1)[0] if label.endswith(")") else label
        return _borrowed_applies(mod.lookup(name), label)
    except Exception:
        return None


def _borrowed_applies(rec, label: str, archetypes=None):
    """mtg-sim looks a deck up by name only, so 'Dimir Midrange' matches the Modern
    deck that borrows another pilot AND the Standard deck with its own. A
    'BORROWED APL' record names the pilot it borrows: keep it only when this deck
    is really run by that pilot."""
    if not rec or rec.get("direction") != "BORROWED APL":
        return rec
    rows = _ARCHETYPES if archetypes is None else archetypes
    module = next((r[3] for r in rows if r[0] == label), None)
    if module is None:
        return rec                      # not in the registry: nothing to check against
    return rec if module.rsplit(".", 1)[-1] in rec.get("why", "") else None


def mismodel_line(label: str, record=None) -> str:
    rec = record if record is not None else mismodel_record(label)
    if not rec:
        return ""
    return (f"  !! Known sim weakness vs {label}: {rec['direction']} (sim {rec['sim']}, real {rec['truth']}). "
            "Trust the direction, not the number.")


def _forge_deck(conn, label: str, pasted: str = "") -> tuple:
    """(main deck, where it comes from): the pasted list, else the archetype's newest one."""
    from analysis.forge_runner import newest_list
    if pasted.strip():
        from gui.tabs.deck_analyzer import parse_arena_decklist
        main, _side = parse_arena_decklist(pasted)
        if not main:
            raise RuntimeError("Could not read the pasted deck: use the Arena export format.")
        return main, "your pasted list"
    found = newest_list(conn, _strip_format_suffix(label), _format_of(label))
    if not found:
        raise RuntimeError(f"No tournament list of {label} on file, so Forge has no deck to play.")
    return found["main"], f"{found['event']}, {found['date']}"


def _run_forge_field(a_label: str, games: int, top: int, deck_text: str = "", stop=None, on_update=None) -> dict:
    """One deck against the newest list of each of the field's top decks."""
    import time
    from analysis.forge_field import field_decks, play_field
    from analysis.forge_runner import find_forge, newest_list
    from db.database import get_connection
    fmt = _format_of(a_label)
    field, words = field_decks(fmt, _strip_format_suffix(a_label), top)
    if not field:
        raise RuntimeError(f"No recent {fmt} field on file to play against.")
    with get_connection() as conn:
        main, source = _forge_deck(conn, a_label, deck_text)
        opponents = []
        for name, share in field:
            found = newest_list(conn, name, fmt) or {}
            real = _lookup_real_matchup(a_label, f"{name} ({fmt.capitalize()})")
            opponents.append({"name": name, "share": share, "main": found.get("main"),
                              "list": f"{found['event']}, {found['date']}" if found else "",
                              "real_a_wr": real["real_a_wr"], "real_n": real["sample_size"]})
    out = {"mode": "forge_field", "a_label": a_label, "a_source": source, "field": words, "n_games": games}
    t0 = time.perf_counter()
    show = (lambda rows: on_update({**out, "rows": [dict(r) for r in rows], "running": True})) if on_update else (lambda rows: None)
    out["rows"] = play_field(main, opponents, games, stop, find_forge(), on_row=show)
    out["elapsed_sec"] = time.perf_counter() - t0
    return out


def format_forge_field(d: dict) -> str:
    played = [r for r in d["rows"] if r["result"]]
    lines = [f"== {d['a_label']} against the field in Forge (full rules, AI players) ==", "",
             f"  Your deck: {d['a_source']}", f"  Field: {d['field']}. Each deck plays its newest tournament list.",
             f"  {len(played)} of {len(d['rows'])} opponents played, {d['n_games']} games each"
             + (" ... still playing" if d.get("running") else ""), "",
             f"  {'Opponent':<26}{'Field':>6}   {'Forge':<17}{'Won':<10}{'Recorded matches':<20}", "  " + "-" * 82]
    for r in d["rows"]:
        g = r["result"]
        real = f"{r['real_a_wr'] * 100:.0f}% (n={r['real_n']})" if r.get("real_a_wr") is not None else "too few"
        if g and g["a_win_pct"] is not None:
            m = margin_pts(g["a_win_pct"], g["a_wins"] + g["b_wins"])
            forge, won = f"{g['a_win_pct']:.0f}% +-{m:.0f}", f"{g['a_wins']}-{g['b_wins']}"
        else:
            forge, won = ("no list on file" if not r["main"] else "failed" if r.get("error") else "not played"), ""
        lines.append(f"  {r['name'][:25]:<26}{r['share'] * 100:>5.1f}%   {forge:<17}{won:<10}{real:<20}"
                     + ("earlier run" if r.get("cached") else "").rstrip())
    dead = [(d["a_label"], next((r["result"]["dead_a"] for r in played if r["result"].get("dead_a")), None))]
    dead += [(r["name"], r["result"].get("dead_b")) for r in played]
    if any(cards for _n, cards in dead):
        lines += ["", "  Cards Forge's AI cannot use (that deck is weaker here than in real play):"]
        lines += [f"    {n}: " + ", ".join(f"{q} {c}" for c, q in cards.items()) for n, cards in dead if cards]
    gone = sorted({c for r in played for c in r["result"].get("unsupported") or ()})
    if gone:
        lines += ["", "  !! Forge does not know these cards and played without them: " + ", ".join(gone)]
    lines += [f"  !! {r['name']}: {r['error'][:120]}" for r in d["rows"] if r.get("error")]
    lines += ["", "No total on purpose. The rules are right, the players are Forge's AI: on the Modern matchups checked",
              "it missed recorded results by about 19 points on average. Where Forge and the recorded matches",
              "disagree, trust the recorded matches; use this to pick games worth playing yourself."]
    return "\n".join(lines)


def _run_forge(a_label: str, b_label: str, n_games: int, deck_text: str = "", stop=None) -> dict:
    """Forge games between the newest tournament lists (or a pasted list for A)."""
    import time
    from analysis.forge_runner import run_matchup
    from db.database import get_connection
    with get_connection() as conn:
        decks, sources = zip(_forge_deck(conn, a_label, deck_text), _forge_deck(conn, b_label))
    t0 = time.perf_counter()
    r = run_matchup(decks[0], decks[1], games=n_games, stop=stop)
    r.update(mode="forge", a_label=a_label, b_label=b_label, a_source=sources[0], b_source=sources[1],
             n_games=r["games"], elapsed_sec=time.perf_counter() - t0)
    real = _lookup_real_matchup(a_label, b_label)
    r.update(real_a_wr=real["real_a_wr"], real_sample_size=real["sample_size"])
    return r


def format_forge(d: dict) -> str:
    a, b = d["a_label"], d["b_label"]
    if not d["games"]:
        return f"== {a} vs {b} | Forge ==\n\nStopped before a game finished."
    decided = d["a_wins"] + d["b_wins"]
    m = margin_pts(d["a_win_pct"], decided) if d["a_win_pct"] is not None else None
    lines = [f"== {a} vs {b} | {d['games']:,} games in Forge (full rules, AI players) ==", "",
             f"  {a}: {d['a_win_pct']}%" + (f"  (+-{m} pts)" if m is not None else ""),
             f"  Games won: {d['a_wins']} - {d['b_wins']}" + (f", {d['draws']} drawn" if d["draws"] else "")]
    if d["play_pct"] is not None:
        lines += [f"  On the play {d['play_pct']}%, on the draw {d['draw_pct']}% (in Forge the loser starts the next game)"]
    lines += ["", f"  {a}: {d['a_source']}", f"  {b}: {d['b_source']}"]
    if d.get("unsupported"):
        lines += ["", "  !! Forge does not know these cards and played the deck without them:",
                  "     " + ", ".join(d["unsupported"])]
    for label, dead in ((a, d.get("dead_a")), (b, d.get("dead_b"))):
        if dead:
            lines += ["", f"  !! Forge's AI cannot use {sum(dead.values())} cards of {label}, so that deck is weaker here than in real play:",
                      "     " + ", ".join(f"{q} {c}" for c, q in dead.items())]
    lines += ["", "-- Against recorded results --"]
    if d.get("real_a_wr") is not None and d["a_win_pct"] is not None:
        pct = round(d["real_a_wr"] * 100, 1)
        gap = sim_vs_real_text(a, d["a_win_pct"], decided, pct, d.get("real_sample_size", 0))
        lines += [f"  Real matches  {pct}%  (n={d.get('real_sample_size', 0)})", f"  {gap}",
                  "  (real matches: all dates on file, so also before the last ban, best of three with",
                  "  sideboards; Forge: today's lists, single games, no sideboards)"]
    else:
        lines.append(f"  Fewer than 10 recorded matches of {a} vs {b}")
    lines += ["", "How to use this: the rules are right, the players are Forge's AI. It is fair with aggro and",
              "midrange, poor with control and combo. On the Modern matchups checked so far it missed recorded",
              "results by about 19 points on average. Use it to watch how lists play out, not to pick a deck."]
    return "\n".join(lines)


class SimulateTab(QWidget):
    """
    Goldfish simulator surface for the analyzer.
    Wraps mtg-sim's engine.runner.run_simulation in a worker thread and
    renders the aggregated SimulationResults in a monospaced pane.
    """

    _forge_update = pyqtSignal(dict)        # progress of a field run, from its worker thread

    def __init__(self):
        super().__init__()
        self._workers = []
        # Active archetype list — filtered by the format dropdown. Populated
        # by _build() before the archetype/opponent combos are filled.
        self._active = []
        # Rolling history of recent sim runs (most recent first). Each entry:
        # {label: str, text: str}. Capped at _HISTORY_CAP.
        self._history = []
        self._build()

    _HISTORY_CAP = 10

    @staticmethod
    def _formats_in_registry() -> list:
        """Return formats present in _ARCHETYPES in declaration order."""
        seen = []
        for r in _ARCHETYPES:
            f = _format_of(r[0])
            if f not in seen:
                seen.append(f)
        return seen

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG)
        layout.setSpacing(theme.SPACE_MD)

        # Header
        hdr = QLabel("Simulate")
        hdr.setStyleSheet(theme.h1_style())
        layout.addWidget(hdr)

        desc = QLabel(
            "Run: your deck alone (how fast it wins) or against one deck, thousands of quick simplified games. "
            "Field: the same against the top decks. The two Forge buttons play real games with full rules: slower, played by an AI."
        )
        desc.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 12px;")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        # Controls row. It wraps: as one fixed row it made the whole window at least
        # 1,640 px wide (visual pass 2026-12-31).
        from gui.widgets.flow_layout import FlowLayout
        ctrl = FlowLayout(h_spacing=theme.SPACE_SM, v_spacing=theme.SPACE_XS)

        ctrl.addWidget(QLabel("Format:"))
        self._fmt = QComboBox()
        for f in self._formats_in_registry():
            self._fmt.addItem(f.capitalize(), userData=f)
        self._fmt.setFixedWidth(120)
        ctrl.addWidget(self._fmt)


        ctrl.addWidget(QLabel("Deck:"))
        self._archetype = QComboBox()
        self._archetype.setMinimumWidth(220)
        ctrl.addWidget(self._archetype)


        ctrl.addWidget(QLabel("vs:"))
        self._opponent = QComboBox()
        self._opponent.setMinimumWidth(220)
        ctrl.addWidget(self._opponent)

        # Populate archetype + opponent combos for the default format
        self._rebuild_archetype_combos()

        self._opponent.currentIndexChanged.connect(self._on_mode_change)
        self._archetype.currentIndexChanged.connect(self._on_archetype_change)
        self._fmt.currentIndexChanged.connect(self._on_format_change)


        ctrl.addWidget(QLabel("Games:"))
        self._n_games = QSpinBox()
        self._n_games.setRange(100, 50000)
        self._n_games.setSingleStep(100)
        self._n_games.setValue(1000)
        ctrl.addWidget(self._n_games)


        self._on_play = QCheckBox("On the play (goldfish only)")
        self._on_play.setChecked(True)
        ctrl.addWidget(self._on_play)


        from gui.icons_util import btn_icon
        self._run_btn = QPushButton(btn_icon("run", color=theme.BTN_FG), "Run")
        self._run_btn.setMinimumWidth(80)
        self._run_btn.clicked.connect(self._on_run)
        ctrl.addWidget(self._run_btn)

        ctrl.addWidget(QLabel("Top:"))
        self._field_top = QComboBox()
        # Labels + int values. 0 = All (the old behavior).
        self._field_top_values = [("All", 0), ("Top 5", 5),
                                   ("Top 8", 8), ("Top 10", 10)]
        for label, _v in self._field_top_values:
            self._field_top.addItem(label)
        self._field_top.setCurrentIndex(2)   # Top 8 default
        self._field_top.setToolTip(
            "Limit the field gauntlet to the top N same-format archetypes "
            "by current scraped meta share — closer to an expected RCQ "
            "field than running against every deck the simulator knows."
        )
        ctrl.addWidget(self._field_top)

        self._field_btn = QPushButton(btn_icon("field"), "Field")
        self._field_btn.setMinimumWidth(80)
        self._field_btn.setToolTip(
            "Run this deck against the selected slice of the field, "
            "weighted by current meta share. Produces an expected field "
            "win rate."
        )
        self._field_btn.clicked.connect(self._on_run_field)
        ctrl.addWidget(self._field_btn)

        self._forge_btn = QPushButton(btn_icon("run"), "Play in Forge")
        self._forge_btn.setToolTip(
            "Play these two decks in Forge, a full Magic rules engine with AI players,\n"
            "using each deck's newest tournament list (or your pasted list).\n"
            "Real rules, three to five minutes per 100 games. Press again to stop.")
        self._forge_btn.clicked.connect(self._on_run_forge)
        self._forge_stop = None
        ctrl.addWidget(self._forge_btn)

        self._forge_field_btn = QPushButton(btn_icon("field"), "Field in Forge")
        self._forge_field_btn.setToolTip(
            "Play this deck in Forge against each of the field's top decks ('Top' sets how many),\n"
            "100 games each, about five minutes per opponent. Results appear as they finish and are\n"
            "kept: a second run plays only what changed. Press again to stop.")
        self._forge_field_btn.clicked.connect(self._on_run_forge_field)
        self._forge_update.connect(self._on_forge_update)
        ctrl.addWidget(self._forge_field_btn)

        # Visual pass 2026-12-31: the four buttons were bare (dark icon on a dark button for Run)
        # and shorter than the dropdowns beside them. Run is the main action; one height for all.
        self._run_btn.setStyleSheet(theme.btn_primary())
        for i in range(ctrl.count()):
            w = ctrl.itemAt(i).widget()
            if w is not None:
                w.setFixedHeight(28)
                if isinstance(w, QPushButton) and not w.styleSheet():
                    w.setStyleSheet(theme.btn_secondary())
        layout.addLayout(ctrl)

        # Status line + indeterminate progress
        from gui.widgets.status_row import StatusRow
        self._status_row = StatusRow()
        self._status = self._status_row.label()        # back-compat alias
        self._progress = self._status_row.progress()   # back-compat alias
        layout.addWidget(self._status_row)

        # Optional: load a saved deck from the analyzer's My Decks tab
        my_decks_row = QHBoxLayout()
        my_decks_row.addWidget(QLabel("Load from My Decks:"))
        self._my_decks_combo = QComboBox()
        self._my_decks_combo.setMinimumWidth(280)
        self._my_decks_combo.currentIndexChanged.connect(self._on_load_my_deck)
        my_decks_row.addWidget(self._my_decks_combo, 1)
        refresh = QPushButton("Refresh")
        refresh.setFixedHeight(28)
        refresh.setStyleSheet(theme.btn_secondary())
        refresh.setMaximumWidth(80)
        refresh.clicked.connect(self._refresh_my_decks)
        my_decks_row.addWidget(refresh)
        layout.addLayout(my_decks_row)
        self._refresh_my_decks()

        # Optional paste-your-own-deck textarea (overrides the archetype's shipped deck)
        paste_hdr = QLabel(
            "Paste your decklist (optional). It replaces the built-in list; the simulator still plays it "
            "the way it plays the deck picked above:"
        )
        paste_hdr.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        paste_hdr.setWordWrap(True)
        layout.addWidget(paste_hdr)

        self._paste = QPlainTextEdit()
        self._paste.setPlaceholderText(
            "4 Monastery Swiftspear\n4 Ragavan, Nimble Pilferer\n...\n\n"
            "Sideboard\n2 Dismember\n..."
        )
        self._paste.setStyleSheet(
            f"background: {theme.INPUT}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.BORDER}; "
            f"font-family: 'Cascadia Mono', 'Consolas', 'Courier New', monospace; "
            f"font-size: 11px; padding: 6px;"
        )
        self._paste.setMaximumHeight(120)
        layout.addWidget(self._paste)

        # Debounced auto-detect: when paste changes, wait 500ms and try to
        # auto-select the best-matching archetype via the KNN classifier.
        self._autodetect_timer = QTimer(self)
        self._autodetect_timer.setSingleShot(True)
        self._autodetect_timer.setInterval(500)
        self._autodetect_timer.timeout.connect(self._auto_detect_archetype)
        self._paste.textChanged.connect(self._autodetect_timer.start)

        # Results header with history + copy button
        results_hdr = QHBoxLayout()
        results_hdr.addWidget(QLabel("<b>Results</b>"))
        results_hdr.addStretch(1)
        results_hdr.addWidget(QLabel("History:"))
        self._history_combo = QComboBox()
        self._history_combo.setMinimumWidth(280)
        self._history_combo.addItem("-- no runs yet --")
        self._history_combo.setToolTip(
            f"Last {self._HISTORY_CAP} sim runs. Pick an older run to "
            f"reload its output and compare against your current run."
        )
        self._history_combo.currentIndexChanged.connect(self._on_history_pick)
        results_hdr.addWidget(self._history_combo)
        self._copy_btn = QPushButton(btn_icon("copy"), "Copy")
        self._copy_btn.setFixedHeight(28)
        self._copy_btn.setStyleSheet(theme.btn_secondary())
        self._copy_btn.setMaximumWidth(80)
        self._copy_btn.setToolTip("Copy the full results text to the clipboard.")
        self._copy_btn.clicked.connect(self._on_copy_results)
        results_hdr.addWidget(self._copy_btn)
        layout.addLayout(results_hdr)

        # Results pane
        self._results = QTextEdit()
        self._results.setReadOnly(True)
        self._results.setStyleSheet(
            f"background: {theme.PANEL}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.BORDER}; "
            f"font-family: 'Cascadia Mono', 'Consolas', 'Courier New', monospace; "
            f"font-size: 12px; padding: 8px;"
        )
        # Pre-populate with the availability message if applicable
        ok, msg = _check_mtg_sim_available()
        if not ok:
            self._results.setPlainText(msg)
            self._status.setText("mtg-sim not configured")
        else:
            # Awaiting-input state: don't open to a blank void.
            self._results.setPlainText(
                "Pick an archetype and press Run for a goldfish simulation "
                "(kill-turn distribution, win-by-turn milestones, mulligan rate).\n\n"
                "Pick an opponent in the 'vs' dropdown for a head-to-head match, "
                "or press Field for an expected win rate against the current "
                "meta-weighted field.\n\n"
                "You can also paste your own decklist above (or load one from "
                "My Decks) to sim your exact 75."
            )
            self._status.setText("Ready - pick a deck and Run.")
        layout.addWidget(self._results, 1)

        # Sync the Goldfish-option enabled state with the default archetype.
        self._on_archetype_change(self._archetype.currentIndex())

    def _rebuild_archetype_combos(self):
        """Repopulate the archetype + opponent combos from the currently-
        selected format. Blocks signals so the archetype-change handler
        doesn't fire mid-rebuild."""
        fmt = self._fmt.currentData() or self._formats_in_registry()[0]
        self._active = [r for r in _ARCHETYPES if _format_of(r[0]) == fmt]

        self._archetype.blockSignals(True)
        self._opponent.blockSignals(True)
        self._archetype.clear()
        self._opponent.clear()
        self._opponent.addItem("Goldfish (no opponent)")
        for label, *_ in self._active:
            self._archetype.addItem(label)
            self._opponent.addItem(label)
        self._archetype.blockSignals(False)
        self._opponent.blockSignals(False)

    def _on_format_change(self, _idx):
        """Swap archetype + opponent combos to the new format's registry."""
        self._rebuild_archetype_combos()
        # Re-apply Goldfish gating for the first archetype of the new format
        self._on_archetype_change(self._archetype.currentIndex())

    def _select_format(self, fmt: str):
        """Set the format dropdown to the requested format, if present.
        No-op when fmt is falsy or not in the dropdown."""
        if not fmt:
            return
        target = fmt.lower()
        for i in range(self._fmt.count()):
            if (self._fmt.itemData(i) or "").lower() == target:
                if self._fmt.currentIndex() != i:
                    self._fmt.setCurrentIndex(i)
                return

    def _on_mode_change(self, idx: int):
        """Gray out the on-play checkbox when a real opponent is selected."""
        goldfish = (idx == 0)
        self._on_play.setEnabled(goldfish)

    def _on_archetype_change(self, a_idx: int):
        """Disable the 'Goldfish (no opponent)' option when the selected
        archetype has no goldfish APL (currently all Standard archetypes).
        Also drop the opponent selection to index 1 if Goldfish was active."""
        if a_idx < 0 or a_idx >= len(self._active):
            return
        has_goldfish = self._active[a_idx][2] is not None
        model = self._opponent.model()
        item = model.item(0) if model else None
        if item is not None:
            flags = item.flags()
            if has_goldfish:
                item.setFlags(flags | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            else:
                item.setFlags(flags & ~Qt.ItemFlag.ItemIsEnabled & ~Qt.ItemFlag.ItemIsSelectable)
                if self._opponent.currentIndex() == 0 and self._opponent.count() > 1:
                    self._opponent.setCurrentIndex(1)

    def _on_run(self):
        ok, msg = _check_mtg_sim_available()
        if not ok:
            self._results.setPlainText(msg)
            return

        a_idx = self._archetype.currentIndex()
        o_idx = self._opponent.currentIndex()
        a = self._active[a_idx]
        n = self._n_games.value()

        self._run_btn.setEnabled(False)
        self._progress.setVisible(True)
        self._results.clear()

        if o_idx == 0:
            # Goldfish mode: just the chosen deck
            a_label, apl_mod, apl_cls, _m_mod, _m_cls, deck_file = a
            if apl_cls is None:
                self._run_btn.setEnabled(True)
                self._progress.setVisible(False)
                self._status.setText(
                    f"{a_label} cannot be run alone yet: pick an opponent."
                )
                self._results.setPlainText(
                    f"{a_label} is a matchup-only archetype (no solo goldfish "
                    f"variant available). Select an opponent in the 'vs' "
                    f"dropdown and try again."
                )
                return
            on_play = self._on_play.isChecked()
            deck_text = self._paste.toPlainText()
            source = "pasted deck" if deck_text.strip() else a_label
            self._status.setText(f"Running {n:,} goldfish games ({source}, {apl_cls}) ...")
            w = DataLoadWorker(_run_goldfish, kwargs=dict(
                apl_module=apl_mod, apl_class=apl_cls,
                deck_file=deck_file, n_games=n, on_play=on_play,
                deck_text=deck_text,
            ))
        else:
            # Matchup mode: A vs B with mixed play/draw
            b = self._active[o_idx - 1]  # opponent dropdown has 'Goldfish' at index 0
            self._status.setText(f"Running {n:,} matches of {a[0]} vs {b[0]} ...")
            w = DataLoadWorker(_run_matchup, kwargs=dict(
                a_label=a[0], a_match_module=a[3], a_match_class=a[4], a_deck_file=a[5],
                b_label=b[0], b_match_module=b[3], b_match_class=b[4], b_deck_file=b[5],
                n_games=n,
            ))

        w.result.connect(self._on_result)
        w.error.connect(self._on_error)
        w.finished.connect(self._on_finished)
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _forge_ready(self) -> bool:
        """False when this press stopped a run, or there is no Forge."""
        if self._forge_stop is not None:            # running: this press stops it
            self._forge_stop.set()
            self._status.setText("Stopping Forge ...")
            return False
        from analysis.forge_runner import find_forge
        if find_forge() is None:
            self._results.setPlainText("Forge is not installed (or config.ini does not say where it is).\n\n"
                                       "Add to config.ini:\n[forge]\nhome = <the Forge folder>\njava = <path to java.exe, 17 or newer>")
            return False
        return True

    def _start_forge(self, button, fn, **kwargs):
        import threading
        self._forge_stop = threading.Event()
        for b in (self._run_btn, self._field_btn, self._forge_btn, self._forge_field_btn):
            b.setEnabled(b is button)
        button.setText("Stop Forge")
        self._progress.setVisible(True)
        self._results.clear()
        w = DataLoadWorker(fn, kwargs=dict(kwargs, deck_text=self._paste.toPlainText(), stop=self._forge_stop))
        w.result.connect(self._on_result)
        w.error.connect(self._on_error)
        w.finished.connect(self._on_finished)
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _on_run_forge_field(self):
        if not self._forge_ready():
            return
        a = self._active[self._archetype.currentIndex()]
        top = self._field_top_values[self._field_top.currentIndex()][1] or 12
        self._start_forge(self._forge_field_btn, _run_forge_field, a_label=a[0], games=100, top=top,
                          on_update=self._forge_update.emit)
        self._status.setText(f"Forge is playing {a[0]} against the top {top} of the field, 100 games each "
                             f"(about {top * 5} min; stop any time, finished matchups are kept) ...")

    def _on_forge_update(self, data: dict):
        if self._forge_stop is not None:            # a late update must not cover the final text
            self._results.setPlainText(format_forge_field(data))

    def _on_run_forge(self):
        if not self._forge_ready():
            return
        o_idx = self._opponent.currentIndex()
        if o_idx <= 0:
            self._status.setText("Pick an opponent first: Forge plays two decks against each other.")
            return
        a, b = self._active[self._archetype.currentIndex()], self._active[o_idx - 1]
        n = min(self._n_games.value(), 300)          # up to about 15 minutes
        self._start_forge(self._forge_btn, _run_forge, a_label=a[0], b_label=b[0], n_games=n)
        self._status.setText(f"Forge is playing {n:,} games of {a[0]} vs {b[0]} (about {max(1, round(n / 100 * 4))} min) ...")

    def _on_run_field(self):
        ok, msg = _check_mtg_sim_available()
        if not ok:
            self._results.setPlainText(msg)
            return

        a_idx = self._archetype.currentIndex()
        a = self._active[a_idx]
        n_per = max(50, min(500, self._n_games.value() // 10 or 100))

        self._run_btn.setEnabled(False)
        self._field_btn.setEnabled(False)
        self._progress.setVisible(True)
        self._results.clear()
        fmt = _format_of(a[0])
        field_entries = [e for e in self._active if e[0] != a[0]]
        top_n = self._field_top_values[self._field_top.currentIndex()][1]
        slice_label = (f"top {top_n}" if top_n
                       else f"{len(field_entries)} archetype(s)")
        self._status.setText(
            f"Running {a[0]} vs {slice_label} of the "
            f"{fmt.capitalize()} field ({n_per} games each) ..."
        )

        w = DataLoadWorker(_run_field_gauntlet, kwargs=dict(
            a_label=a[0], a_match_module=a[3], a_match_class=a[4], a_deck_file=a[5],
            field_entries=field_entries,
            n_per_matchup=n_per,
            top_n=top_n,
        ))
        w.result.connect(self._on_result)
        w.error.connect(self._on_error)
        w.finished.connect(self._on_finished)
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _on_result(self, data: dict):
        elapsed = data.get("elapsed_sec") or 0.001
        mode = data.get("mode")

        if mode == "matchup":
            gps = data["n_games"] / elapsed
            self._status.setText(f"Complete: {elapsed:.2f}s, {gps:.0f} games/sec")
            text = self._format_matchup(data)
            hist_label = (f"{data['a_label']} vs {data['b_label']}  "
                          f"{data['a_win_pct']}%  (n={data['n_games']})")
        elif mode == "forge":
            self._status.setText(f"Forge played {data['games']:,} games in {elapsed:.0f}s")
            text = format_forge(data)
            hist_label = (f"Forge: {data['a_label']} vs {data['b_label']}  "
                          f"{data['a_win_pct']}%  (n={data['games']})")
        elif mode == "forge_field":
            done = sum(1 for r in data["rows"] if r["result"])
            self._status.setText(f"Forge: {done} of {len(data['rows'])} opponents played ({elapsed / 60:.0f} min)")
            text = format_forge_field(data)
            hist_label = f"Forge: {data['a_label']} vs field  ({done} opponents)"
        elif mode == "field_gauntlet":
            self._status.setText(
                f"Field gauntlet complete: {data['total_matches']:,} games in "
                f"{elapsed:.1f}s ({data['total_matches']/elapsed:.0f} games/sec)"
            )
            text = self._format_field(data)
            exp = round(data["expected_field_wr"] * 100, 1)
            hist_label = (f"{data['a_label']} vs field  {exp}%  "
                          f"(n={data['total_matches']})")
        else:
            gps = data["n_games"] / elapsed
            self._status.setText(f"Complete: {elapsed:.2f}s, {gps:.0f} games/sec")
            text = self._format_goldfish(data)
            wr = round(data["win_rate"] * 100, 1)
            hist_label = (f"{data['archetype']} goldfish  {wr}%  "
                          f"(n={data['n_games']})")

        self._results.setPlainText(text)
        self._push_history(hist_label, text)

    def _push_history(self, label: str, text: str):
        """Prepend a run to the history combo (most-recent first, capped)."""
        from datetime import datetime
        stamp = datetime.now().strftime("%H:%M:%S")
        self._history.insert(0, {"label": f"{stamp}  {label}", "text": text})
        if len(self._history) > self._HISTORY_CAP:
            self._history = self._history[:self._HISTORY_CAP]
        self._history_combo.blockSignals(True)
        self._history_combo.clear()
        for h in self._history:
            self._history_combo.addItem(h["label"])
        self._history_combo.blockSignals(False)

    def _on_history_pick(self, idx: int):
        if 0 <= idx < len(self._history):
            self._results.setPlainText(self._history[idx]["text"])

    @staticmethod
    def _format_goldfish(data: dict) -> str:
        lines = [
            f"== {data['archetype']} | {data['n_games']:,} games (goldfish) ==",
            "",
            f"Win rate       : {data['win_rate']*100:.1f}%",
        ]
        if data.get("avg_kill_turn") is not None:
            lines.append(f"Avg kill turn  : {data['avg_kill_turn']:.2f}")
        if data.get("median_kill_turn") is not None:
            lines.append(f"Median kill    : {data['median_kill_turn']:.0f}")
        lines.extend([
            f"Win by T3      : {data['win_by_t3']}%",
            f"Win by T4      : {data['win_by_t4']}%",
            f"Win by T5      : {data['win_by_t5']}%",
            f"Avg mulligans  : {data['avg_mulligans']:.2f}  ({data['mull_rate']}% mulled)",
            "",
            "Kill turn distribution:",
        ])
        for turn, pct in data.get("kill_distribution", {}).items():
            bar = "\u2588" * int(pct / 2)
            lines.append(f"  T{turn:2d}  {pct:5.1f}%  {bar}")
        return "\n".join(lines)

    @staticmethod
    def _format_matchup(data: dict) -> str:
        a, b = data["a_label"], data["b_label"]
        n = data["n_games"]
        a_wins = data["a_wins"]
        b_wins = data["b_wins"]
        a_pct = data["a_win_pct"]
        b_pct = round(100 - a_pct, 1)
        lines = [
            f"== {a} vs {b} | {n:,} matches (mixed play/draw) ==",
            "",
            f"  {a:35s} {a_wins:5d} wins  ({a_pct}%)",
            f"  {b:35s} {b_wins:5d} wins  ({b_pct}%)",
            "",
            f"Avg match length: {data['avg_turns']} turns",
            f"Avg winner hand : {data.get('avg_winner_hand', 7.0):.2f} cards  "
            f"({data.get('pct_winner_kept_7', 100.0)}% kept 7)",
        ]

        # Calibration overlay: sim prediction vs real-match data + personal record
        lines.extend(["", "-- Sim vs real-match data --"])
        real_wr = data.get("real_a_wr")
        personal_wr = data.get("personal_wr")

        # Sim row always present
        m = margin_pts(a_pct, n)
        lines.append(f"  Sim predicts  {a:24s}  {a_pct:5.1f}%  (n={n}" + (f", +-{m} pts)" if m is not None else ")"))
        flag = mismodel_line(b, data.get("mismodel"))
        if flag:
            lines.append(flag)

        # Community real data
        if real_wr is not None:
            real_pct = round(real_wr * 100, 1)
            sample = data.get("real_sample_size", 0)
            lines.append(f"  Real (meta)   {a:24s}  {real_pct:5.1f}%  (n={sample})")
            lines.append(f"  Sim vs meta   {'':24s}  {sim_vs_real_text(a, a_pct, n, real_pct, sample)}")
        else:
            lines.append(f"  Real (meta)   (fewer than 10 recorded matches of {a} vs {b})")

        # User's personal match log
        if personal_wr is not None and data.get("personal_total", 0) > 0:
            personal_pct = round(personal_wr * 100, 1)
            total = data["personal_total"]
            wins = data["personal_wins"]
            losses = data["personal_losses"]
            delta_p = round(a_pct - personal_pct, 1)
            sign_p = "+" if delta_p >= 0 else ""
            lines.append(f"  Your log      {a:24s}  {personal_pct:5.1f}%  "
                         f"({wins}W-{losses}L, n={total})")
            lines.append(f"  Sim vs you    {'':24s}  {sign_p}{delta_p} pts")
        else:
            lines.append(f"  Your log      (no personal matches logged for {a} vs {b})")

        # Most-common cards in winning opening hands (per side)
        a_top = data.get("a_winner_hand_top") or []
        b_top = data.get("b_winner_hand_top") or []
        if a_top or b_top:
            lines.extend(["", "-- Cards in winning opening hands --"])
            if a_top:
                lines.append(f"  [{a} winners, n={data.get('a_wins_with_hand', 0)}]")
                for item in a_top:
                    lines.append(f"    {item['name']:32s} {item['pct']:5.1f}%")
            if b_top:
                lines.append(f"  [{b} winners, n={data.get('b_wins_with_hand', 0)}]")
                for item in b_top:
                    lines.append(f"    {item['name']:32s} {item['pct']:5.1f}%")

        lines.extend(["", "Kill turn distribution (winner):"])
        for turn, pct in data.get("kill_distribution", {}).items():
            bar = "\u2588" * int(pct / 2)
            lines.append(f"  T{turn:2d}  {pct:5.1f}%  {bar}")
        return "\n".join(lines)

    def _on_error(self, msg: str):
        self._status.setText("Error")
        self._results.setPlainText(f"Simulation failed:\n\n{msg}")

    def _on_copy_results(self):
        text = self._results.toPlainText()
        if not text.strip():
            self._status.setText("Nothing to copy — run a sim first.")
            return
        QApplication.clipboard().setText(text)
        prev = self._status.text()
        self._status.setText("Copied to clipboard.")
        # Restore previous status after 2 seconds
        QTimer.singleShot(2000, lambda: self._status.setText(prev))

    @staticmethod
    def _format_field(data: dict) -> str:
        a = data["a_label"]
        n = data["n_per_matchup"]
        expected = round(data["expected_field_wr"] * 100, 1)
        coverage = round(data["coverage_meta_share"] * 100, 1)
        fmt = _format_of(a).capitalize()
        top_n = data.get("top_n", 0) or 0
        slice_tag = f" top {top_n}" if top_n else ""

        lines = [
            f"== {a} vs{slice_tag} field ({fmt}) | {n} games per matchup ==",
            "",
            f"Expected field WR: {expected}%  "
            f"(weighted over {len(data['per_matchup'])} covered archetypes, "
            f"{coverage}% of meta)",
            "",
            "Per matchup (sorted by meta share):",
            f"Each Sim WR is good to about +-{margin_pts(50, n) or 0:.0f} pts at {n} games; "
            "these are simulated games, not recorded matches.",
            "",
            f"  {'Opponent':32s} {'Meta%':>7s} {'Sim WR':>8s}",
            f"  {'-'*32} {'-'*7} {'-'*8}",
        ]
        sorted_matchups = sorted(data["per_matchup"],
                                 key=lambda m: m["meta_share"], reverse=True)
        flagged = []
        for m in sorted_matchups:
            share_pct = m["meta_share"] * 100
            sim_pct = m["sim_wr"] * 100
            star = " *" if share_pct == 0 else ""
            rec = m["mismodel"] if "mismodel" in m else mismodel_record(m["opp_label"])
            if rec:
                flagged.append(f"  ! {m['opp_label']}: {rec['direction']} (sim {rec['sim']}, real {rec['truth']})")
            lines.append(
                f"  {m['opp_label']:32s} {share_pct:>6.1f}% {sim_pct:>7.1f}%{star}{' !' if rec else ''}"
            )
        lines.extend([
            "",
            "* = archetype has no meta-share data in the scraped DB; "
            "uniform-weighted into the expected WR.",
        ])
        if flagged:
            lines.extend(["", "! = the sim is known to model this matchup wrong. Trust the direction, not the "
                              "number; the expected field WR above includes these rows as simulated."] + flagged)
        return "\n".join(lines)

    def _on_finished(self):
        self._run_btn.setEnabled(True)
        self._field_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._forge_stop = None
        self._forge_btn.setText("Play in Forge")
        self._forge_field_btn.setText("Field in Forge")
        self._forge_btn.setEnabled(True)
        self._forge_field_btn.setEnabled(True)

    def _auto_detect_archetype(self):
        """Parse the paste text, ask KNN for the best matching archetype,
        select it in the dropdown if we ship an APL for it.
        Silent no-op when:
          - paste is empty or too small to classify
          - classifier can't confidently identify
          - returned archetype isn't in our registry
        """
        text = self._paste.toPlainText().strip()
        if len(text) < 20:
            return  # too short to be a deck

        try:
            # Reuse the analyzer's existing parser
            from gui.tabs.deck_analyzer import parse_arena_decklist
            main, _side = parse_arena_decklist(text)
            if not main or sum(main.values()) < 40:
                return  # not a plausible 60-card deck

            from analysis.knn_classifier import hybrid_classify
            from analysis.archetypes import normalize as norm_arch
            # Classify against the currently-selected format (the visible
            # registry). If the user has the wrong format selected for
            # their paste, they switch the dropdown and it re-detects.
            fmt = self._fmt.currentData() or "modern"
            arch = hybrid_classify(main, format_name=fmt)
            if not arch:
                return

            target_norm = norm_arch(arch).lower()
            for i, entry in enumerate(self._active):
                entry_label_bare = _strip_format_suffix(entry[0])
                if norm_arch(entry_label_bare).lower() == target_norm:
                    if self._archetype.currentIndex() != i:
                        self._archetype.setCurrentIndex(i)
                        self._status.setText(
                            f"Auto-detected: {arch} -> {entry[0]} selected."
                        )
                    return
            self._status.setText(
                f"Auto-detected: {arch} (no APL in {fmt.capitalize()} registry "
                f"— switch the Format dropdown if the deck is a different format)."
            )
        except Exception:
            # Silent — classifier may be missing its model file, etc.
            pass

    def _refresh_my_decks(self):
        """Populate the My Decks dropdown from the saved_decks table."""
        self._my_decks_combo.blockSignals(True)
        self._my_decks_combo.clear()
        self._my_decks_combo.addItem("-- choose a saved deck --")
        self._my_decks_cache = []
        try:
            from db.saved_decks import get_decks
            decks = get_decks()
            for d in decks:
                fmt = d.get("format", "") or "?"
                label = f"{d.get('name', '(unnamed)')}  [{fmt}]"
                self._my_decks_combo.addItem(label)
                self._my_decks_cache.append(d)
        except Exception:
            # DB missing / not bootstrapped yet — silently skip.
            pass
        self._my_decks_combo.blockSignals(False)

    def _on_load_my_deck(self, idx: int):
        if idx <= 0:
            return
        if idx - 1 >= len(self._my_decks_cache):
            return
        deck = self._my_decks_cache[idx - 1]
        text = self._deck_to_text(deck)
        # Switch to the saved deck's format so autodetect + archetype combo
        # scope to the right registry.
        self._select_format((deck.get("format") or "").lower().strip())
        self._paste.setPlainText(text)
        self._status.setText(
            f"Loaded '{deck.get('name', '(unnamed)')}' into the paste area. "
            f"Pick the deck above that plays most like it, then Run."
        )

    @staticmethod
    def _deck_to_text(deck: dict) -> str:
        """Format a saved-deck dict ({name, mainboard: {card: qty}, sideboard: {...}}) as plain text."""
        lines = []
        mb = deck.get("mainboard") or {}
        for card, qty in sorted(mb.items()):
            lines.append(f"{qty} {card}")
        sb = deck.get("sideboard") or {}
        if sb:
            lines.append("")
            lines.append("Sideboard")
            for card, qty in sorted(sb.items()):
                lines.append(f"{qty} {card}")
        return "\n".join(lines)

    def set_deck_paste(self, deck_text: str, source_label: str = "",
                       format_hint: str = None):
        """External entry: load a decklist into the paste area.
        Used by cross-tab 'Simulate this deck' actions (from Deck Analyzer,
        Deck Search, Dashboard avg-deck, etc.). Does NOT auto-run.

        format_hint: 'modern' / 'standard' / etc. When provided, pre-selects
        the first archetype of that format so KNN auto-detect classifies in
        the right format.
        """
        self._select_format(format_hint)
        self._paste.setPlainText(deck_text)
        if source_label:
            self._status.setText(
                f"Loaded '{source_label}' into the paste area. "
                f"Pick the deck above that plays most like it, then Run."
            )

    def set_matchup(self, a_label: str, b_label: str,
                    format_hint: str = None) -> tuple:
        """External entry for 'jump to this matchup from another tab'.
        Sets the archetype + opponent dropdowns to the requested labels.

        If a label already carries a format suffix ('(Modern)'/'(Standard)'),
        matches exactly. Otherwise uses format_hint + normalized-name
        fuzzy-matching so callers like Match Log (which store bare
        archetype names) can dispatch without knowing the registry's
        labeling convention.

        Returns (a_ok, b_ok) — True for each side we could resolve.
        Updates the status line if either side wasn't found.
        """
        # Switch the format dropdown first so both labels resolve against
        # the right registry. Prefer explicit hint, then infer from a_label.
        self._select_format(format_hint or _format_of(a_label))

        def _resolve(label, opponent_mode=False):
            count = self._opponent.count() if opponent_mode else self._archetype.count()
            combo = self._opponent if opponent_mode else self._archetype
            start = 1 if opponent_mode else 0   # skip 'Goldfish' opponent entry
            for i in range(start, count):
                if combo.itemText(i) == label:
                    return i
            # Fuzzy match: same format (from hint or label suffix) + same
            # normalized archetype name.
            try:
                from analysis.archetypes import normalize as norm_arch
            except Exception:
                return None
            target_fmt = (format_hint or _format_of(label)).lower()
            target_arch = norm_arch(_strip_format_suffix(label)).lower()
            for i in range(start, count):
                entry_label = combo.itemText(i)
                if _format_of(entry_label) != target_fmt:
                    continue
                bare = _strip_format_suffix(entry_label)
                if norm_arch(bare).lower() == target_arch:
                    return i
            return None

        a_idx = _resolve(a_label, opponent_mode=False)
        b_idx = _resolve(b_label, opponent_mode=True)
        a_ok = a_idx is not None
        b_ok = b_idx is not None

        if a_ok:
            self._archetype.setCurrentIndex(a_idx)
        if b_ok:
            self._opponent.setCurrentIndex(b_idx)

        if not a_ok or not b_ok:
            missing = []
            if not a_ok:
                missing.append(f"the simulator does not know '{a_label}'")
            if not b_ok:
                missing.append(f"the simulator does not know '{b_label}'")
            self._status.setText(" / ".join(missing) + ". Pick the closest match manually.")
        return (a_ok, b_ok)

    def cleanup(self):
        """Called by main_window on close — stops any running workers."""
        if self._forge_stop is not None:
            self._forge_stop.set()                   # kills the Forge processes within a second
        for w in self._workers:
            try:
                if w.isRunning():
                    w.quit()
                    w.wait(1000)
            except RuntimeError:
                # Worker may have already been deleted; ignore.
                pass
