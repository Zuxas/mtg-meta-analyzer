"""
PostEventDialog — given a logged tournament event, compare what you
actually faced against what the meta predicted.

Answers questions like:
  - Did I encounter the field I expected? (meta share vs actual share)
  - How did my per-matchup WR compare to scraped real-match data?
  - Which matchups over-represented vs the meta? (lucky / unlucky field)
"""
from collections import Counter

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

import gui.theme as theme


class PostEventDialog(QDialog):
    def __init__(self, parent=None, matches: list = None):
        """matches: full match_log rows from db.match_log.get_matches()."""
        super().__init__(parent)
        self.setWindowTitle("Post-Event Analysis")
        self.setMinimumSize(*theme.DIALOG_LG)
        self.setStyleSheet(f"background: {theme.BG}; color: {theme.TEXT};")
        self._matches = matches or []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD,
                                theme.SPACE_MD, theme.SPACE_MD)
        lay.setSpacing(theme.SPACE_SM)

        hdr = QLabel("Post-Event Analysis")
        hdr.setStyleSheet(theme.h1_style())
        lay.addWidget(hdr)

        desc = QLabel(
            "For a completed event, compare the opponents you actually "
            "faced against the meta's expected share at the time, and "
            "your per-matchup record against scraped real-match data."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        lay.addWidget(desc)

        ctrl = QHBoxLayout()
        ctrl.addWidget(QLabel("Event:"))
        self._event_combo = QComboBox()
        self._event_combo.setMinimumWidth(360)
        self._populate_events()
        self._event_combo.currentIndexChanged.connect(self._on_event_changed)
        ctrl.addWidget(self._event_combo)
        ctrl.addStretch()

        self._summary_lbl = QLabel("")
        self._summary_lbl.setStyleSheet(
            f"color: {theme.ACCENT}; font-weight: bold;"
        )
        ctrl.addWidget(self._summary_lbl)
        lay.addLayout(ctrl)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels([
            "Opponent", "You faced", "Expected %",
            "Your WR", "Everyone's WR", "Verdict"
        ])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, 6):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        lay.addWidget(self._table, 1)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet(theme.btn_secondary())
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        lay.addLayout(close_row)

        if self._event_combo.count() > 0:
            self._on_event_changed(0)

    def _populate_events(self):
        """The events of the match list, newest first. A name used on many days (Arena
        ladder, leagues) is one entry per day: "56 rounds" of ladder is not an event."""
        days, order = {}, []
        for m in self._matches:
            event = (m.get("event_name") or "").strip()
            if event:
                days.setdefault(event, set()).add((m.get("event_date") or "")[:10])
        for m in self._matches:
            event, day = (m.get("event_name") or "").strip(), (m.get("event_date") or "")[:10]
            key = (event, day if len(days.get(event, ())) > 3 else None)
            if event and key not in order:
                order.append(key)
        for key in order:
            same = self._rows_of(key)
            n = len(same)
            self._event_combo.addItem(f"{key[0].replace('_', ' ')}  ({(same[0].get('event_date') or '')[:10]}, "
                                      f"{n} match{'' if n == 1 else 'es'})", userData=key)

    def _rows_of(self, key) -> list:
        return [m for m in self._matches if (m.get("event_name") or "").strip() == key[0]
                and key[1] in (None, (m.get("event_date") or "")[:10])]

    def _on_event_changed(self, idx: int):
        if idx < 0:
            return
        key = self._event_combo.itemData(idx)
        if not key:
            return
        same = self._rows_of(key)
        if not same:
            return
        fmt = (same[0].get("format") or "modern").lower()
        date = (same[0].get("event_date") or "")[:10]

        # Count actual opponents
        opp_counts = Counter()
        opp_records = {}   # opp -> [wins, losses, draws]
        for m in same:
            opp = (m.get("opp_deck") or "").strip()
            if opp.lower() in ("", "deck"):
                opp = "Unknown deck"
            opp_counts[opp] += 1
            rec = opp_records.setdefault(opp, [0, 0, 0])
            r = (m.get("result") or "").lower()
            if r == "win":   rec[0] += 1
            elif r == "loss": rec[1] += 1
            elif r == "draw": rec[2] += 1
        total_rounds = sum(opp_counts.values())

        # Meta share at event date
        from analysis.win_rates import get_meta_standings, get_real_matchup_winrates
        from analysis.archetypes import normalize as norm_arch
        from datetime import datetime, timedelta
        try:
            event_dt = datetime.fromisoformat(date) if date else datetime.now()
        except Exception:
            event_dt = datetime.now()
        since = event_dt - timedelta(weeks=4)
        try:
            standings = get_meta_standings(fmt, since=since, until=event_dt + timedelta(days=1), top=200,
                                            min_appearances=1)
        except Exception:
            standings = []
        expected_share = {}
        total_apps = sum(s.get("appearances", 0) for s in standings)
        for s in standings:
            key = norm_arch(s.get("archetype", "")).lower()
            if total_apps > 0:
                expected_share[key] = s.get("appearances", 0) / total_apps

        # Scraped real-match WR
        my_deck = next((d for m in same if (d := (m.get("my_deck") or "").strip())), "")
        my_norm = norm_arch(my_deck).lower()
        try:
            # names lowered on both sides: the lookup was lower case, the table was not, and
            # this column was empty for every match ever logged
            real = {norm_arch(a).lower(): {norm_arch(b).lower(): st for b, st in opps.items()}
                    for a, opps in get_real_matchup_winrates(fmt, min_matches=20).items()}
        except Exception:
            real = {}

        # Render rows
        rows = []
        for opp, count in opp_counts.most_common():
            opp_norm = norm_arch(opp).lower()
            expected = expected_share.get(opp_norm, 0.0)
            actual = count / total_rounds if total_rounds else 0

            w, l, d = opp_records[opp]
            decisive = w + l
            your_wr = (w / decisive) if decisive else None

            scraped_wr = None
            if my_norm in real and opp_norm in real[my_norm]:
                scraped_wr = real[my_norm][opp_norm]["win_rate"]
            elif opp_norm in real and my_norm in real[opp_norm]:
                scraped_wr = 1.0 - real[opp_norm][my_norm]["win_rate"]

            rows.append({
                "opp": opp, "count": count, "expected": expected,
                "actual": actual, "your_wr": your_wr,
                "scraped_wr": scraped_wr, "record": (w, l, d),
            })

        self._table.setRowCount(len(rows))
        for ri, r in enumerate(rows):
            self._table.setItem(ri, 0, QTableWidgetItem(r["opp"]))

            w, l, d = r["record"]
            rec = f"{r['count']}×  ({w}-{l}-{d})"
            item = QTableWidgetItem(rec)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(ri, 1, item)

            exp_pct = r["expected"] * 100
            exp_item = QTableWidgetItem(f"{exp_pct:.1f}%"
                                         if exp_pct else "—")
            exp_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if exp_pct == 0:
                exp_item.setForeground(QColor(theme.TEXT_OFF))
            exp_item.setToolTip(
                f"Expected share of the field (meta standings in the 4 "
                f"weeks before {date})."
            )
            self._table.setItem(ri, 2, exp_item)

            if r["your_wr"] is not None:
                you_item = QTableWidgetItem(f"{r['your_wr']*100:.0f}%")
                you_item.setForeground(theme.winrate_fg(r["your_wr"]))
            else:
                you_item = QTableWidgetItem("—")
                you_item.setForeground(QColor(theme.TEXT_OFF))
            you_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(ri, 3, you_item)

            if r["scraped_wr"] is not None:
                sc_item = QTableWidgetItem(f"{r['scraped_wr']*100:.0f}%")
                sc_item.setForeground(theme.winrate_fg(r["scraped_wr"]))
            else:
                sc_item = QTableWidgetItem("—")
                sc_item.setForeground(QColor(theme.TEXT_OFF))
            sc_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._table.setItem(ri, 4, sc_item)

            verdict, tip = _verdict(r)
            v_item = QTableWidgetItem(verdict)
            v_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            v_item.setToolTip(tip)
            color_map = {
                "Met it a lot": theme.WARN,
                "Better than most": theme.OK,
                "Worse than most": theme.ERR,
                "As expected": theme.TEXT_DIM,
            }
            v_item.setForeground(QColor(color_map.get(verdict, theme.TEXT)))
            self._table.setItem(ri, 5, v_item)


        wins = sum(r["record"][0] for r in rows)
        losses = sum(r["record"][1] for r in rows)
        draws = sum(r["record"][2] for r in rows)
        self._summary_lbl.setText(
            f"{wins}-{losses}-{draws}  · "
            + (f"playing {my_deck}" if my_deck else "no deck on these matches, so no comparison")
        )


MIN_MATCHES = 5      # your matches against one deck before your win rate says anything


def _verdict(r: dict) -> tuple:
    """(label, tooltip). Empty label when there is nothing to compare or too little to say:
    every row used to read AS EXPECTED, even with no expected share and no win rate."""
    n, mine, all_ = r["count"], r["your_wr"], r["scraped_wr"]
    if mine is not None and all_ is not None and n >= MIN_MATCHES:
        tip = f"You won {mine:.0%} of {n}; recorded matches between the two decks: {all_:.0%}."
        if mine - all_ >= 0.15:
            return "Better than most", tip
        if all_ - mine >= 0.15:
            return "Worse than most", tip
        return "As expected", tip
    if r["expected"] > 0 and n >= 3 and r["actual"] - r["expected"] >= 0.10:
        return "Met it a lot", (f"{r['actual']:.0%} of your matches; it was {r['expected']:.0%} of the lists "
                                "posted in the 4 weeks before.")
    return "", f"{n} match{'' if n == 1 else 'es'}: too few to say anything."
