"""Header "What's new" button: the marker and what opening it stores."""
import pytest

from gui.widgets import whats_new as W

TEXT = "# What's new\n\n## 2026-12-30\n- a\n\n## 2026-12-29\n- b\n"


def test_newest_section_date():
    assert W.newest_section_date(TEXT) == "2026-12-30"
    assert W.newest_section_date("## 2026-01-02\n## 2026-11-30\n### 2027-01-01\n") == "2026-11-30"
    assert W.newest_section_date("") == W.newest_section_date(None) == W.newest_section_date("## soon") == ""


def test_has_news():
    assert W.has_news(TEXT, None) and W.has_news(TEXT, "2026-12-29") and W.has_news(TEXT, 5)
    assert not W.has_news(TEXT, "2026-12-30") and not W.has_news(TEXT, "2027-01-01")
    assert not W.has_news("no sections", None)


def test_the_shipped_file_has_a_dated_section():
    assert W.newest_section_date(W.read_text()) >= "2026-12-30"


@pytest.fixture
def state(monkeypatch, tmp_path):
    from PyQt6.QtWidgets import QApplication, QDialog
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("gui.state.PREFERENCES_PATH", tmp_path / "preferences.json")
    monkeypatch.setattr("gui.state.UIState._instance", None)
    monkeypatch.setattr(QDialog, "show", lambda self: None)     # never put a window up in a test
    monkeypatch.setattr(QDialog, "raise_", lambda self: None)
    yield tmp_path
    app.processEvents()


def test_marker_goes_once_opened(state, monkeypatch):
    f = state / "WHATS_NEW.md"
    f.write_text(TEXT, encoding="utf-8")
    monkeypatch.setattr(W, "WHATS_NEW_PATH", f)
    btn = W.WhatsNewButton()
    assert btn.text() == "What's new (new)"
    btn.click()
    assert btn.text() == "What's new" and "a" in btn._browser.toPlainText()
    assert W.WhatsNewButton().text() == "What's new"                     # seen: stays quiet
    f.write_text("## 2027-01-05\n- c\n\n" + TEXT, encoding="utf-8")       # a newer section arrives
    assert W.WhatsNewButton().text() == "What's new (new)"


def test_missing_file_is_quiet(state, monkeypatch):
    monkeypatch.setattr(W, "WHATS_NEW_PATH", state / "absent.md")
    btn = W.WhatsNewButton()
    assert btn.text() == "What's new"
    btn.click()
    assert "Nothing listed yet" in btn._browser.toPlainText()
