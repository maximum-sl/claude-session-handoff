#!/usr/bin/env python3
"""
SessionStart hook: print a short startup status block.

Claude Code injects this hook's stdout into the agent's context at session
start. Keep output tight, signals only. Never block startup.

What it surfaces:
- Today's date
- Current git branch + dirty state
- Whether today's session log exists (auto-creates a stub if missing)
- Whether yesterday's session log exists (so you remember to read it)
- A reminder that /compact triggers structured handoff
"""

import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path


def project_root() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or
                Path(__file__).resolve().parents[2])


def handoff_dir() -> Path:
    override = os.environ.get("CLAUDE_HANDOFF_DIR")
    if override:
        return Path(override)
    return project_root() / "sessions"


def run(cmd: list[str], timeout: float = 2.0) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, cwd=project_root())
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def git_state() -> str:
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"]).strip() or "?"
    status = run(["git", "status", "--short"])
    lines = [l for l in status.splitlines() if l.strip()]
    modified = sum(1 for l in lines if not l.startswith("??"))
    untracked = sum(1 for l in lines if l.startswith("??"))
    return f"{branch} ({modified} modified, {untracked} untracked)"


def session_today() -> str:
    today = date.today().isoformat()
    p = handoff_dir() / f"{today}.md"
    if p.exists():
        return f"present ({p.stat().st_size}B)"
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            f"# {today}\n\n"
            "## Session 1\n\n"
            "### Active task\n[Verbatim user request, filled once stated]\n\n"
            "### Decisions\n\n"
            "### Open threads\n"
        )
        return "stub created"
    except Exception:
        return "missing (could not create)"


def session_yesterday() -> str:
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    p = handoff_dir() / f"{yesterday}.md"
    if p.exists():
        return f"present ({p.stat().st_size}B), worth a quick read"
    return "none"


def main() -> int:
    try:
        today = date.today().isoformat()
        lines = [
            f"## Session start, {today}",
            f"- branch: {git_state()}",
            f"- today's session log: {session_today()}",
            f"- yesterday's session log: {session_yesterday()}",
            "- Type `/compact` to trigger structured handoff before compaction.",
        ]
        print("\n".join(lines))
    except Exception as e:
        print(f"## Session start\n- hook error: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
