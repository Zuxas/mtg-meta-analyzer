"""
scripts/checkout_guard.py

Run first by every scheduled .bat (#67). Logs the branch + commit the
scheduled job is about to run, and REFUSES (exit 2) when the checkout is not
on `main`.

Why: the Task Scheduler checkout sat on a feature branch 40 commits behind
main for two months, so none of the merged fixes ran against the live DB
(the nightly kept mass-renaming archetypes with the pre-#17 code). Feature
work belongs in worktrees, never in the scheduled checkout.

Escape hatch: set MTG_ALLOW_NON_MAIN=1 to run anyway (logged loudly).
Branch unverifiable (git missing, timeout, not a checkout): also refused --
the scheduled jobs always run from a checkout, so "unknown" is not "main".
"""
import os
import subprocess
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED_BRANCH = "main"
OVERRIDE_ENV = "MTG_ALLOW_NON_MAIN"


def _git(*args, cwd=_ROOT):
    """stdout of a git command, or None when git/the repo is unavailable."""
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True,
                           encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _same_path(a, b):
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def check(git=_git, env=os.environ, root=_ROOT):
    """(exit_code, lines). 0 = run, 2 = refuse."""
    # The checkout must be THIS project dir, not an enclosing repo that happens
    # to contain a git-less copy of it.
    top = git("rev-parse", "--show-toplevel")
    commit = git("rev-parse", "--short", "HEAD") if top and _same_path(top, root) else None
    # Full symbolic ref: a tag named "main" can't masquerade, detached HEAD -> None.
    ref = git("symbolic-ref", "--quiet", "HEAD") if commit else None
    if ref and ref.startswith("refs/heads/"):
        branch = ref[len("refs/heads/"):]
    else:
        branch = "HEAD" if commit else None
    subject = (git("log", "-1", "--format=%cs %s") or "") if commit else ""
    lines = [f"[checkout] branch={branch or '?'} commit={commit or '?'} "
             f"{subject}".rstrip()]

    if branch != REQUIRED_BRANCH:
        if branch is None:
            what = ("an unverifiable checkout (git missing/failed, not a checkout, "
                    "or the repo root is not this project dir)")
        elif branch == "HEAD":
            what = "a detached HEAD (or the branch lookup failed)"
        else:
            what = f"branch '{branch}'"
        msg = (f"[checkout] ERROR: scheduled job is on {what}, not "
               f"'{REQUIRED_BRANCH}'. Merged fixes are NOT running. Fix: "
               f"git checkout {REQUIRED_BRANCH} && git pull (do feature work "
               f"in a worktree).")
        if env.get(OVERRIDE_ENV) == "1":
            return 0, lines + [msg, f"[checkout] {OVERRIDE_ENV}=1 set -- running anyway"]
        return 2, lines + [msg, f"[checkout] Refusing to run "
                                f"(set {OVERRIDE_ENV}=1 to override)."]

    # Behind per the last fetch only -- no network here, so this can under-report.
    behind = git("rev-list", "--count", f"HEAD..origin/{REQUIRED_BRANCH}")
    if behind and behind.isdigit() and int(behind) > 0:
        lines.append(f"[checkout] WARNING: {behind} commit(s) behind "
                     f"origin/{REQUIRED_BRANCH} (as of last fetch) -- git pull")
    return 0, lines


def main():
    # Subject text must never crash the check (cp1252 console / redirected log).
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rc, lines = check()
    for line in lines:
        print(line)
    sys.stdout.flush()
    return rc


if __name__ == "__main__":
    sys.exit(main())
