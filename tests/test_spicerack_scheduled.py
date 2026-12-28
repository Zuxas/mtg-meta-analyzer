"""#73: the scheduled Spicerack step is off by default; when enabled it counts
consecutive failures per format (mocked subprocess exit codes)."""
import json

from scripts import run_fill_from_prefs as R


def _state(path):
    return json.loads(path.read_text())


def test_disabled_by_default_runs_nothing(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(R, "run", lambda cmd, label: calls.append(cmd) or 0)
    R.run_spicerack(["modern"], state_path=tmp_path / "s.json")
    assert calls == [] and not (tmp_path / "s.json").exists()


def test_enabled_counts_failures_and_resets_on_success(monkeypatch, tmp_path):
    p = tmp_path / "s.json"
    rcs = iter([1, 1, 0])
    monkeypatch.setattr(R, "run", lambda cmd, label: next(rcs))
    R.run_spicerack(["modern", "vintage"], enabled=True, state_path=p)   # vintage skipped
    R.run_spicerack(["modern"], enabled=True, state_path=p)
    blob = json.dumps(_state(p))
    assert "vintage" not in blob.lower()
    assert '"consecutive_failures": 2' in blob
    R.run_spicerack(["modern"], enabled=True, state_path=p)
    assert '"consecutive_failures": 0' in json.dumps(_state(p))
