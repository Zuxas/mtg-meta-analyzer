"""Header button "What's new": opens docs/WHATS_NEW.md, a plain-words list of what
changed in the app. The button is marked "(new)" until the newest dated section has
been opened once. Nothing opens by itself at launch."""
import re
from pathlib import Path

from PyQt6.QtWidgets import QDialog, QPushButton, QTextBrowser, QVBoxLayout

import gui.theme as theme
from gui.state import UIState
from gui.state_keys import WHATS_NEW_SEEN

WHATS_NEW_PATH = Path(__file__).resolve().parent.parent.parent / "docs" / "WHATS_NEW.md"
LABEL = "What's new"


def newest_section_date(text: str) -> str:
    """The latest '## YYYY-MM-DD' heading in the file, '' when there is none."""
    return max(re.findall(r"^## (\d{4}-\d{2}-\d{2})", text or "", flags=re.M), default="")


def has_news(text: str, seen) -> bool:
    newest = newest_section_date(text)
    return bool(newest) and newest > (seen if isinstance(seen, str) else "")


def read_text() -> str:
    try:
        return WHATS_NEW_PATH.read_text(encoding="utf-8")
    except OSError:
        return ""


class WhatsNewButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(LABEL, parent)
        self.setStyleSheet(theme.btn_secondary())
        self.setFixedHeight(28)
        self.setToolTip("What changed in the app, newest first, in plain words.")
        self._dialog = None
        self.clicked.connect(self.open)
        self.refresh()

    def refresh(self):
        new = has_news(read_text(), UIState.instance().get(WHATS_NEW_SEEN))
        self.setText(f"{LABEL} (new)" if new else LABEL)

    def open(self):
        text = read_text()
        if self._dialog is None:
            self._dialog = QDialog(self.window())
            self._dialog.setWindowTitle(LABEL)
            self._dialog.resize(720, 640)
            lay = QVBoxLayout(self._dialog)
            self._browser = QTextBrowser()
            self._browser.setOpenExternalLinks(True)
            lay.addWidget(self._browser)
        self._browser.setMarkdown(text or "Nothing listed yet: the list lives in docs/WHATS_NEW.md.")
        newest = newest_section_date(text)
        if newest:
            UIState.instance().set(WHATS_NEW_SEEN, newest)
        self.refresh()
        self._dialog.show()          # non-modal: the app stays usable behind it
        self._dialog.raise_()
