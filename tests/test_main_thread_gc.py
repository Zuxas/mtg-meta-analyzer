"""Cyclic garbage is collected on the main thread, on demand (gui/main_thread_gc.py)."""
import gc
import weakref

from gui import main_thread_gc


class _Node:
    pass


def test_automatic_collection_is_off_under_pytest():
    assert not gc.isenabled()


def test_collect_if_due_collects_cycles_once_over_the_threshold(monkeypatch):
    a = _Node()
    a.me = a                       # a cycle: only the collector can free it
    ref = weakref.ref(a)
    del a
    monkeypatch.setattr(main_thread_gc, "_threshold", (10**9, 10, 10))
    assert main_thread_gc.collect_if_due() == -1
    assert ref() is not None       # under the threshold: nothing ran
    monkeypatch.setattr(main_thread_gc, "_threshold", (-1, 10**9, 10**9))
    assert main_thread_gc.collect_if_due() == 0
    assert ref() is None


def test_install_collects_from_a_gui_thread_timer(monkeypatch):
    import time
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    main_thread_gc.install()
    first = main_thread_gc._timer
    main_thread_gc.install()                     # a second call changes nothing
    assert main_thread_gc._timer is first and first.isActive()
    assert not gc.isenabled()
    a = _Node()
    a.me = a
    ref = weakref.ref(a)
    del a
    monkeypatch.setattr(main_thread_gc, "_threshold", (-1, 10**9, 10**9))
    end = time.time() + 3.0
    while ref() is not None and time.time() < end:
        app.processEvents()
        time.sleep(0.02)
    assert ref() is None, "the timer never ran a collection"
