"""Disk-cached Scryfall card image fetcher.

cache_path() returns the on-disk JPEG path for a given (name, grpid).
load_pixmap() returns a QPixmap, fetching from Scryfall on cache miss.

load_pixmap() blocks on a cache miss (up to 8 s per card). A widget built on
the UI thread uses cached_pixmap() + request_fetch() instead: draw what is on
disk now, download the rest on the thread pool, and redraw when
notifier().fetched fires.
"""
from __future__ import annotations

import re
import urllib.parse
from pathlib import Path
from typing import Optional

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None  # type: ignore

CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "card_images"
SCRYFALL_NAMED_URL = "https://api.scryfall.com/cards/named"


def _slugify(name: str) -> str:
    """Normalize a card name to a filesystem-safe slug. Split cards keep only
    the front half so 'Roaring Furnace // Steaming Sauna' -> 'roaring_furnace'."""
    front, _, _ = name.partition("//")
    s = front.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "unknown"


def cache_path(*, card_name: str, grpid: Optional[int]) -> Path:
    """Where this card's JPEG would live on disk."""
    if grpid:
        return CACHE_DIR / f"{grpid}.jpg"
    return CACHE_DIR / f"{_slugify(card_name)}.jpg"


def _fetch_url_bytes(url: str) -> Optional[bytes]:
    """Return raw bytes from a URL, or None on any failure."""
    if requests is None:
        return None
    try:
        resp = requests.get(url, timeout=8, allow_redirects=True)
        if resp.status_code == 200 and resp.content:
            return resp.content
    except Exception:
        return None
    return None


def fetch_to_cache(*, card_name: str, grpid: Optional[int]) -> Optional[Path]:
    """Download the small Scryfall image for card_name; write to cache.

    Returns the cache path on success, None on failure (no Scryfall match,
    network error, etc.)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = cache_path(card_name=card_name, grpid=grpid)
    if path.exists() and path.stat().st_size > 0:
        return path
    front, _, _ = card_name.partition("//")
    params = urllib.parse.urlencode({
        "exact": front.strip(),
        "format": "image",
        "version": "small",
    })
    blob = _fetch_url_bytes(f"{SCRYFALL_NAMED_URL}?{params}")
    if blob is None:
        return None
    try:
        path.write_bytes(blob)
    except OSError:
        return None
    return path


def load_pixmap(*, card_name: str, grpid: Optional[int]):
    """Return a QPixmap for this card, or None if unavailable.

    Imports QPixmap lazily so this module is safe to import in headless tests.
    """
    path = fetch_to_cache(card_name=card_name, grpid=grpid)
    if path is None:
        return None
    try:
        from PyQt6.QtGui import QPixmap
    except ImportError:
        return None
    px = QPixmap(str(path))
    return px if not px.isNull() else None


def cached_pixmap(*, card_name: str, grpid: Optional[int]):
    """QPixmap from the disk cache only; None on a miss. Never touches the network."""
    path = cache_path(card_name=card_name, grpid=grpid)
    try:
        if not (path.exists() and path.stat().st_size > 0):
            return None
        from PyQt6.QtGui import QPixmap
    except (OSError, ImportError):
        return None
    px = QPixmap(str(path))
    return px if not px.isNull() else None


_inflight: set = set()
_failed: set = set()     # no Scryfall match or no network: do not retry this session
_notifier = None


def notifier():
    """Process-wide QObject whose fetched(str) signal fires, on the receiver's
    thread, when a requested download has finished (argument: the cache path;
    the file is absent if the download failed)."""
    global _notifier
    if _notifier is not None:
        from PyQt6 import sip
        if sip.isdeleted(_notifier):     # outlived its QApplication
            _notifier = None
    if _notifier is None:
        from PyQt6.QtCore import QObject, pyqtSignal

        class _Notifier(QObject):
            fetched = pyqtSignal(str)

        _notifier = _Notifier()
    return _notifier


def request_fetch(*, card_name: str, grpid: Optional[int]) -> bool:
    """Download this card's image on the global thread pool. Returns True if a
    download was started; False if it is cached, already running, or already
    failed this session."""
    key = str(cache_path(card_name=card_name, grpid=grpid))
    if key in _inflight or key in _failed:
        return False
    if cached_pixmap(card_name=card_name, grpid=grpid) is not None:
        return False
    from PyQt6.QtCore import QRunnable, QThreadPool
    note = notifier()

    class _Job(QRunnable):
        def run(self):
            try:
                if fetch_to_cache(card_name=card_name, grpid=grpid) is None:
                    _failed.add(key)
            finally:
                _inflight.discard(key)
                try:
                    note.fetched.emit(key)
                except RuntimeError:
                    pass    # the notifier went away with its QApplication

    _inflight.add(key)
    QThreadPool.globalInstance().start(_Job())
    return True


def image_loader(parent, on_ready, delay_ms: int = 150):
    """What a widget needs to draw cards without blocking: an object with
    .pixmap(card_name=, grpid=) -> cached QPixmap or None (and the download
    started), and .reset() before each redraw. `on_ready()` is called once,
    `delay_ms` after the last awaited download lands. Parented to `parent`,
    so it goes away with the widget."""
    from PyQt6.QtCore import QObject, QTimer

    class _Loader(QObject):
        def __init__(self):
            super().__init__(parent)
            self._waiting: set = set()
            self._timer = QTimer(self)
            self._timer.setSingleShot(True)
            self._timer.setInterval(delay_ms)
            self._timer.timeout.connect(on_ready)
            notifier().fetched.connect(self._fetched)

        def reset(self) -> None:
            self._waiting.clear()

        def pixmap(self, *, card_name, grpid):
            px = cached_pixmap(card_name=card_name, grpid=grpid)
            if px is None and request_fetch(card_name=card_name, grpid=grpid):
                self._waiting.add(str(cache_path(card_name=card_name, grpid=grpid)))
            return px

        def _fetched(self, path: str) -> None:
            if path in self._waiting:
                self._timer.start()

    return _Loader()
