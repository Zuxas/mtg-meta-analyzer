"""Run Python's cyclic garbage collector on the GUI thread only.

WHY
---
CPython starts a cyclic collection in whichever thread happens to make the
allocation that crosses the threshold. The app's loaders (DataLoadWorker and
friends) allocate heavily, so the collection often starts in a worker thread --
and collects whatever garbage cycles exist at that moment, including closed
dialogs, replaced widgets and finished QThreads. Destroying a QObject from a
thread other than its own is undefined behaviour in Qt: nothing fails at that
point, and the process dies later inside the event loop with an access violation
and no Python traceback.

Found 2026-12-30 from a test that crashed about one run in four
(test_gauntlet's TournamentPrepTab test, inside QApplication.processEvents):
every crashing run had a collection in a worker thread during an EARLIER test
that collected objects (24 and 71 in the two logged runs); with the collection
moved to the main thread the same runs were clean. It also fits the capture run
of 2026-12-29 that died entering the Search tab with no traceback.

HOW
---
Automatic collection is switched off (reference counting still frees everything
that is not in a cycle, immediately) and a QTimer on the GUI thread runs the
collector when the usual thresholds are crossed. The tests do the same from
tests/conftest.py, once before each test.
"""
import gc

_threshold = gc.get_threshold()
_timer = None


def collect_if_due() -> int:
    """Collect on the calling thread if the allocation counts crossed the
    thresholds automatic collection would have used. Returns the generation
    collected, or -1. Call it from the GUI thread only."""
    c0, c1, c2 = gc.get_count()
    if c0 <= _threshold[0]:
        return -1
    gen = 2 if c2 > _threshold[2] else 1 if c1 > _threshold[1] else 0
    gc.collect(gen)
    return gen


def install(interval_ms: int = 1000) -> None:
    """Switch automatic collection off and collect from a GUI-thread timer.
    Needs a QApplication; calling it again does nothing."""
    global _timer
    if _timer is not None:
        return
    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication
    gc.disable()
    _timer = QTimer(QApplication.instance())
    _timer.timeout.connect(collect_if_due)
    _timer.start(interval_ms)
