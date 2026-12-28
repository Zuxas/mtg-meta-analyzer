"""#67: scheduled jobs must run main -- log branch+commit, refuse otherwise."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.checkout_guard import _git, check

ROOT = Path(__file__).resolve().parents[1]
SCHEDULED = ["background_fill.bat", "run_daily.bat", "run_scryfall_weekly.bat"]


def fake_git(branch="main", commit="abc1234", behind="0", top=str(ROOT)):
    answers = {
        ("rev-parse", "--show-toplevel"): top,
        ("rev-parse", "--short", "HEAD"): commit,
        ("symbolic-ref", "--quiet", "HEAD"): branch and f"refs/heads/{branch}",
        ("log", "-1", "--format=%cs %s"): "2026-12-01 some subject",
        ("rev-list", "--count", "HEAD..origin/main"): behind,
    }
    return lambda *a: answers.get(a)


def test_main_runs_and_logs_branch_and_commit():
    rc, lines = check(git=fake_git(), env={}, root=str(ROOT))
    assert rc == 0
    assert "branch=main commit=abc1234" in lines[0]


def test_feature_branch_refuses():
    rc, lines = check(git=fake_git(branch="feat/mtgo-match-import"), env={})
    assert rc == 2
    assert any("feat/mtgo-match-import" in l and "ERROR" in l for l in lines)


def test_detached_head_refuses():
    # symbolic-ref fails on a detached HEAD
    rc, lines = check(git=fake_git(branch=None), env={})
    assert rc == 2
    assert any("detached HEAD" in l for l in lines)


def test_override_env_runs_but_still_logs_error():
    rc, lines = check(git=fake_git(branch="wip"), env={"MTG_ALLOW_NON_MAIN": "1"})
    assert rc == 0
    assert any("ERROR" in l for l in lines)


def test_behind_origin_warns_without_refusing():
    rc, lines = check(git=fake_git(behind="40"), env={})
    assert rc == 0
    assert any("40 commit(s) behind" in l for l in lines)


def test_unverifiable_checkout_refuses():
    # git missing / timed out / not a checkout: unknown is not "main".
    rc, lines = check(git=lambda *a: None, env={})
    assert rc == 2
    assert "branch=? commit=?" in lines[0]
    assert any("unverifiable" in l and "ERROR" in l for l in lines)


def test_head_lookup_fails_inside_checkout_refuses():
    git = fake_git()
    rc, _ = check(git=lambda *a: None if a[0] == "symbolic-ref" else git(*a), env={})
    assert rc == 2


def _git_init(path, *commit_args):
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(path)]
    subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
    # --no-gpg-sign: don't inherit the machine's commit-signing config.
    subprocess.run(g + ["commit", "-q", "--no-gpg-sign", "--allow-empty",
                        *commit_args], check=True)
    return g


def _real_check(root, env=None):
    return check(git=lambda *a: _git(*a, cwd=str(root)), env=env or {}, root=str(root))


def test_real_repo_root_on_main_runs(tmp_path):
    _git_init(tmp_path, "-m", "x")
    rc, lines = _real_check(tmp_path)
    assert rc == 0, lines
    assert "branch=main" in lines[0]


def test_gitless_copy_inside_another_repo_refuses(tmp_path):
    # A copy of the project with no .git, nested in an unrelated repo on main,
    # must not borrow that repo's branch.
    _git_init(tmp_path, "-m", "x")
    copy = tmp_path / "deployment-copy"
    copy.mkdir()
    rc, lines = _real_check(copy)
    assert rc == 2
    assert "branch=? commit=?" in lines[0]


def test_tag_named_main_does_not_confuse_branch(tmp_path):
    g = _git_init(tmp_path, "-m", "x")
    subprocess.run(g + ["-c", "tag.gpgSign=false", "tag", "--no-sign", "-a", "-m", "t", "main"], check=True)
    rc, lines = _real_check(tmp_path)
    assert rc == 0, lines
    assert "branch=main " in lines[0] + " "


def test_real_detached_head_refuses(tmp_path):
    g = _git_init(tmp_path, "-m", "x")
    subprocess.run(g + ["checkout", "-q", "--detach"], check=True)
    rc, lines = _real_check(tmp_path)
    assert rc == 2
    assert any("detached HEAD" in l for l in lines)


def test_unverifiable_checkout_override_runs():
    rc, lines = check(git=lambda *a: None, env={"MTG_ALLOW_NON_MAIN": "1"})
    assert rc == 0
    assert any("running anyway" in l for l in lines)


def test_git_output_decoded_as_utf8(tmp_path):
    subject = "café ✓ 🤖"
    _git_init(tmp_path, "-m", subject)
    assert _git("log", "-1", "--format=%s", cwd=str(tmp_path)) == subject


@pytest.mark.parametrize("bat", SCHEDULED)
def test_scheduled_bat_pinned_to_crlf(bat):
    # cmd.exe misparses LF-only .bat files; .gitattributes must pin CRLF.
    r = subprocess.run(["git", "check-attr", "eol", "--", bat], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.stdout.strip().endswith("eol: crlf")
    # ...and the bytes cmd.exe will read really are CRLF (an LF launcher is not
    # reliably caught by the cmd smoke below: the misparse depends on layout).
    data = (ROOT / bat).read_bytes()
    assert data.count(b"\n") == data.count(b"\r\n") > 0


@pytest.mark.parametrize("bat", SCHEDULED)
def test_scheduled_bat_runs_guard_before_any_work(bat):
    lines = (ROOT / bat).read_text(encoding="utf-8").splitlines()
    work = [i for i, l in enumerate(lines)
            if l.startswith("%PYTHON%") and "checkout_guard" not in l]
    guard = [i for i, l in enumerate(lines) if "checkout_guard.py" in l
             and not l.lstrip().upper().startswith("REM")]
    assert guard and work and guard[0] < work[0]
    # the guard's exit code must abort the .bat
    assert "exit /b" in "\n".join(lines[guard[0]:guard[0] + 6])


# Stub layout per launcher: every downstream script/module writes WORK_RAN.
_STUBS = {
    "background_fill.bat": ["scripts/run_fill_from_prefs.py", "scripts/sync_archetypes.py"],
    "run_daily.bat": ["main.py", "db/__init__.py", "db/maintenance.py"],
    "run_scryfall_weekly.bat": ["scrapers/__init__.py", "scrapers/scryfall.py"],
}


@pytest.mark.skipif(sys.platform != "win32", reason="cmd.exe smoke")
@pytest.mark.parametrize("bat", SCHEDULED)
@pytest.mark.parametrize("guard_rc,expect_work", [(2, False), (0, True)])
def test_scheduled_bat_aborts_on_guard_failure(tmp_path, bat, guard_rc, expect_work):
    """Real cmd.exe run of each launcher against stub scripts: a refusing guard
    must be logged, stop all work AND surface its exit code (#16/#67). The
    launcher is copied byte-for-byte, so an LF-only checkout fails here."""
    shutil.copy(ROOT / bat, tmp_path)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "checkout_guard.py").write_text(
        f"import sys; print('[checkout] stub'); sys.exit({guard_rc})")
    for rel in _STUBS[bat]:
        f = tmp_path / rel
        f.parent.mkdir(exist_ok=True)
        f.write_text("" if rel.endswith("__init__.py") else
                     "open('WORK_RAN', 'w').close()")
    r = subprocess.run(["cmd", "/d", "/c", str(tmp_path / bat)],
                       cwd=tmp_path, capture_output=True, timeout=120)
    log = "".join(p.read_text(errors="replace") for p in (tmp_path / "logs").glob("*.log"))
    assert "[checkout] stub" in log
    assert (tmp_path / "WORK_RAN").exists() is expect_work
    if not expect_work:
        assert r.returncode == guard_rc
