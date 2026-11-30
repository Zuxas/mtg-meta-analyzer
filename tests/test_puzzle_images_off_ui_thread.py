"""#71: building a puzzle board must not download card images on the UI thread.

A cache miss used to block for the whole download (up to 8 s a card, and the
Puzzles tab builds a board at construction). Now the board draws what is on
disk, downloads the rest on the thread pool, and redraws when they arrive.
"""
import time

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtGui import QColor, QImage
from PyQt6.QtWidgets import QApplication, QLabel

from analysis.puzzles.scene_builder import CardInZone, PlayerState, Scene
from gui.widgets import card_image_cache as cic


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setattr(cic, "CACHE_DIR", tmp_path)
    cic._inflight.clear()
    cic._failed.clear()
    return QApplication.instance() or QApplication([])


def _scene(name):
    import dataclasses

    def blank(cls, **over):
        vals = {}
        for f in dataclasses.fields(cls):
            if f.name in over:
                vals[f.name] = over[f.name]
            elif f.default is not dataclasses.MISSING:
                vals[f.name] = f.default
            elif f.default_factory is not dataclasses.MISSING:
                vals[f.name] = f.default_factory()
            else:
                vals[f.name] = {int: 0, str: "", bool: False, list: []}.get(f.type, None)
        return cls(**vals)

    card = blank(CardInZone, name=name)
    you = blank(PlayerState, life=20, battlefield_creatures=[card])
    return blank(Scene, you=you, opp=blank(PlayerState, life=20))


def _pictures(widget):
    return [l for l in widget.findChildren(QLabel) if l.pixmap() and not l.pixmap().isNull()]


def test_cached_pixmap_never_fetches(app, monkeypatch):
    def boom(url):
        raise AssertionError("cached_pixmap reached the network")
    monkeypatch.setattr(cic, "_fetch_url_bytes", boom)
    assert cic.cached_pixmap(card_name="Grizzly Bears", grpid=None) is None


@pytest.mark.image_fetch
def test_board_draws_first_and_fills_the_image_in_later(app, monkeypatch):
    from gui.widgets.puzzle_scene import PuzzleSceneWidget

    def slow_download(*, card_name, grpid):
        time.sleep(0.6)                      # a slow Scryfall
        path = cic.cache_path(card_name=card_name, grpid=grpid)
        img = QImage(20, 28, QImage.Format.Format_RGB32)
        img.fill(QColor("red"))
        img.save(str(path), "JPG")
        return path
    monkeypatch.setattr(cic, "fetch_to_cache", slow_download)

    start = time.monotonic()
    widget = PuzzleSceneWidget(_scene("Grizzly Bears"))
    built_in = time.monotonic() - start
    assert built_in < 0.4, f"board construction waited for the download ({built_in:.2f}s)"
    assert not _pictures(widget)             # placeholder for now

    deadline = time.monotonic() + 5
    while not _pictures(widget) and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    assert _pictures(widget), "the image never replaced the placeholder"
    widget.deleteLater()


@pytest.mark.image_fetch
def test_a_failed_download_is_not_retried(app, monkeypatch):
    calls = []
    monkeypatch.setattr(cic, "fetch_to_cache", lambda **kw: calls.append(kw) or None)
    assert cic.request_fetch(card_name="No Such Card", grpid=None) is True
    from PyQt6.QtCore import QThreadPool
    QThreadPool.globalInstance().waitForDone(3000)
    assert cic.request_fetch(card_name="No Such Card", grpid=None) is False
    assert len(calls) == 1


@pytest.mark.image_fetch
def test_replay_board_fills_images_in_later_too(app, monkeypatch):
    from gui.widgets.replay_board_panel import ReplayBoardPanel

    def slow_download(*, card_name, grpid):
        time.sleep(0.6)
        path = cic.cache_path(card_name=card_name, grpid=grpid)
        img = QImage(20, 28, QImage.Format.Format_RGB32)
        img.fill(QColor("red"))
        img.save(str(path), "JPG")
        return path
    monkeypatch.setattr(cic, "fetch_to_cache", slow_download)

    side = {"battlefield": [], "graveyard": [], "exile": [], "hand": [],
            "hand_count": 0, "library_count": 0}
    board = {"seq": 1, "you": dict(side, battlefield=[{"instance_id": 1, "grpid": 100,
                                                        "name": "Mountain"}]),
             "opp": dict(side)}
    panel = ReplayBoardPanel()
    start = time.monotonic()
    panel.render(board, {"seq": 1})
    assert time.monotonic() - start < 0.4, "render waited for the download"
    assert not _pictures(panel)

    deadline = time.monotonic() + 5
    while not _pictures(panel) and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.02)
    assert _pictures(panel), "the image never replaced the placeholder"
    panel.deleteLater()
