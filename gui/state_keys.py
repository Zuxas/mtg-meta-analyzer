"""Central registry of UIState dotted-path keys.

All tabs reference state via these constants instead of hardcoded strings,
so the path namespace is discoverable, renamable, and typo-safe.
"""

# Global state
LAST_ACTIVE_TAB_PATH = "global.last_active_tab_path"
GLOBAL_FORMAT = "global.format"  # written by palette format actions; read by open_archetype_detail
UI_LEVEL = "global.ui_level"  # "basic" | "pro" — Basic hides the advanced sub-tabs
WHATS_NEW_SEEN = "global.whats_new_seen"  # "YYYY-MM-DD" - newest docs/WHATS_NEW.md section already opened
DASH_BANNER_DISMISSED = "global.dash_banner_dismissed"  # bool — Dashboard "first 3 things" banner
WINDOW_GEOMETRY = "global.window_geometry"  # [x, y, w, h] — last non-maximized main window rect
WINDOW_MAXIMIZED = "global.window_maximized"  # bool — True if maximized when last closed

# Dashboard
DASHBOARD_TIMEFRAME = "tabs.dashboard.timeframe"
DASHBOARD_SELECTED_ARCHETYPE = "tabs.dashboard.selected_archetype"  # reserved; not yet wired

# My Decks
MY_DECKS_SELECTED_DECK_ID = "tabs.my_decks.selected_deck_id"

# Charts
CHARTS_TIMEFRAME = "tabs.charts.timeframe"
CHARTS_CHART_TYPE = "tabs.charts.chart_type"
CHARTS_FORMAT = "tabs.charts.format"
CHARTS_TOP_N = "tabs.charts.top_n"
CHARTS_COMPARE_ARCHETYPES = "tabs.charts.compare_archetypes"

# Matchup Data (heatmap_tab.py)
MATCHUP_DATA_FORMAT = "tabs.matchup_data.format"
MATCHUP_DATA_TIMEFRAME = "tabs.matchup_data.timeframe"

# Scout
PREP_LAST_ARCHETYPE = "tabs.prep_checklist.last_archetype"   # {"archetype", "format"}: typed box only
SCOUT_DAYS = "tabs.scout.days"
SCOUT_FORMAT = "tabs.scout.format"
SCOUT_TOP = "tabs.scout.top"
SCOUT_TARGET_ARCHETYPES = "tabs.scout.target_archetypes"

# Puzzles
PUZZLES_DAILY_TARGET = "tabs.puzzles.daily_target"  # int 1-50; Solve tab daily session target

# Match History replay viewer
MATCH_HISTORY_REPLAY_VIEWER_MODE = "tabs.match_history.replay_viewer_mode"  # "full" | "classic"

# Palette recents
PALETTE_RECENTS = "palette_recents"

# Matchup overlay (transparent always-on-top window over MTGA)
OVERLAY_GEOMETRY = "overlay.geometry"  # [x, y, w, h]
OVERLAY_LOCKED = "overlay.locked"       # bool (default True = click-through)
OVERLAY_COMPACT = "overlay.compact"     # bool (default False)
OVERLAY_NOTES_OPEN = "overlay.notes_open"  # bool (default True)
OVERLAY_DECKLIST_OPEN = "overlay.decklist_open"  # bool (default False)
OVERLAY_OPACITY = "overlay.opacity"  # float [0.30, 1.00], default 0.95
OVERLAY_OPP_OVERRIDE = "overlay.opp_override"  # str, empty => Auto
OVERLAY_DECK_OVERRIDE = "overlay.deck_override"  # int deck_id, 0 => Auto

# Event Finder
EVENT_FINDER_ZIPCODE     = "tabs.event_finder.zipcode"
EVENT_FINDER_RADIUS      = "tabs.event_finder.radius"
EVENT_FINDER_EVENT_TYPE  = "tabs.event_finder.event_type"
EVENT_FINDER_FORMAT      = "tabs.event_finder.format"
EVENT_FINDER_DATE_WINDOW = "tabs.event_finder.date_window"
EVENT_HUB_ZIP = "tabs.event_hub.zip"
EVENT_SCOPE = "global.event_scope"
