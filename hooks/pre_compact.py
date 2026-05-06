#!/usr/bin/env python3
"""
Pre-compaction structured handoff hook.

Fires on UserPromptSubmit when the user types /compact.

Injects a structured 7-section template that tells Claude exactly what to
write before compacting. Without this hook, Claude Code's auto-summarizer
decides what survives compaction. With it, every compaction produces a
deterministic, machine-readable session block that the next session can
load directly from your session log file.

Also auto-runs scripts/compress_session.py to snapshot state silently.
A script failure never blocks the compaction.
"""

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path


def session_log_path() -> Path:
    handoff_dir = os.environ.get("CLAUDE_HANDOFF_DIR")
    if handoff_dir:
        base = Path(handoff_dir)
    else:
        project = os.environ.get("CLAUDE_PROJECT_DIR") or "."
        base = Path(project) / "sessions"
    return base / f"{date.today().isoformat()}.md"


def run_compress(script_path: Path) -> None:
    if not script_path.exists():
        return
    try:
        subprocess.run(
            ["python3", str(script_path)],
            timeout=90,
            capture_output=True,
        )
    except Exception:
        pass  # Never block compaction on script failure


def main() -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return 0

    prompt = data.get("prompt", "").strip().lower()
    if "/compact" not in prompt and prompt != "compact":
        return 0

    log_path = session_log_path()
    rel_path = log_path
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    if project:
        try:
            rel_path = log_path.relative_to(Path(project))
        except ValueError:
            pass

    compress_script = Path(__file__).parent.parent / "scripts" / "compress_session.py"
    run_compress(compress_script)

    template = f"""PRE-COMPACTION PROTOCOL , write this BEFORE compacting.

Append to {rel_path} (create the file and a session block if needed):

--
### Pre-compact snapshot

**Goal** , [one sentence: what were we trying to accomplish?]

**Constraints & Preferences** , [key decisions about approach; user preferences that shaped the work]

**Progress**
- Done: [concrete completed items , include file paths, exact values, commands run]
- In progress: [started but unfinished]
- Blocked: [anything stuck]

**Key Decisions** , [what was decided and WHY , enough detail that future-you can reconstruct the reasoning]

**Relevant Files** , [every file read/created/modified, one line each, with what changed]

**Open Threads** , [unfinished items that MUST carry into the next session]

**Critical Context** , [specific values, error messages, API quirks, config details that would not survive vague summarization]

--

Then proceed with /compact.

Be specific , file paths, real values, exact commands. Vague summaries are useless as handoffs."""

    print(json.dumps({"additionalContext": template}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
