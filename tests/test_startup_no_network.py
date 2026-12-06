"""#71 item 4: constructing MainWindow must make no network call.

The window is built on the UI thread before it appears. Any blocking HTTP
during construction freezes the app at launch -- and with a slow or absent
network it can hang for a minute (the original Puzzles-tab symptom: a
`requests.get(..., timeout=8)` per uncached card image, on the UI thread).

This pins the contract at the `requests` / `urllib` layer: construction
records-and-raises on any outbound call, and the probe fails if even one
was attempted (an attempt swallowed by a try/except is still the bug this
guards against). It complements the socket-level autouse guard in conftest
-- that blocks DNS for the whole suite, this names *construction* as the
thing that must not reach for the network and says so in one place.

Runs in a SUBPROCESS for the same reason as test_fresh_db_launch: a fresh
interpreter with MTG_META_DB set is the only faithful fresh-install
simulation (several modules bind their DB path at import), and constructing
~17 Qt tabs in-process leaves QThreads that are fatal at teardown under
Qt 6.10.
"""
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

_CHILD = textwrap.dedent("""
    import os, sys, traceback

    # Install the network guard BEFORE importing anything that builds the UI,
    # so a module-level or constructor-time call is caught too. Record every
    # attempt (an attempt is the bug even if the caller swallows the error)
    # and raise, so a propagated failure is visible as well.
    attempts = []

    def _blocked(label):
        def guard(*a, **k):
            target = a[0] if a else k.get("url") or k.get("fullurl") or "?"
            attempts.append(label + " " + str(target)[:80])
            raise AssertionError("network call during MainWindow construction: " + label)
        return guard

    import requests
    requests.get = _blocked("requests.get")
    requests.post = _blocked("requests.post")
    requests.request = _blocked("requests.request")
    requests.Session.request = lambda self, *a, **k: _blocked("Session.request")(*a, **k)

    import urllib.request as _ur
    _ur.urlopen = _blocked("urllib.urlopen")

    from db.database import init_db
    init_db()

    from PyQt6.QtWidgets import QApplication
    app = QApplication([])

    failures = []
    keep = []
    try:
        import gui.main_window as mw
        # Same stubs test_fresh_db_launch uses: these are launch-time side
        # effects (startup dialog, MTGA auto-sync), not window construction.
        for attr in ("_startup_check", "_auto_sync_mtga_on_launch"):
            if hasattr(mw.MainWindow, attr):
                setattr(mw.MainWindow, attr, lambda self: None)
        keep.append(mw.MainWindow())
    except Exception as exc:
        failures.append("MainWindow -> " + type(exc).__name__ + ": " + str(exc))

    if attempts:
        failures.append("NETWORK_ATTEMPTS:" + " | ".join(attempts))

    print("PROBE_FAILURES:" + "||".join(failures))
    sys.stdout.flush()
    os._exit(0)
""")


@pytest.fixture(scope="module")
def _qt_available():
    pytest.importorskip("PyQt6")


def _run(tmp_path):
    env = dict(os.environ)
    env["MTG_META_DB"] = str(tmp_path / "fresh.db")
    env["MTG_META_ARCHIVE_DB"] = str(tmp_path / "fresh_archive.db")
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONPATH"] = str(REPO_ROOT)
    proc = subprocess.run(
        [sys.executable, "-c", _CHILD],
        capture_output=True, text=True, timeout=300, cwd=str(REPO_ROOT), env=env,
    )
    marker = "PROBE_FAILURES:"
    for line in proc.stdout.splitlines():
        if line.startswith(marker):
            payload = line[len(marker):].strip()
            return [f for f in payload.split("||") if f]
    raise AssertionError(
        "probe produced no verdict (crashed before reporting)\n"
        f"exit={proc.returncode}\nstdout:\n{proc.stdout[-2000:]}\n"
        f"stderr:\n{proc.stderr[-2000:]}"
    )


def test_main_window_makes_no_network_call_during_construction(_qt_available, tmp_path):
    failures = _run(tmp_path)
    assert not failures, (
        "MainWindow construction reached for the network (it must not -- it "
        "blocks the UI thread at launch):\n  " + "\n  ".join(failures)
    )
