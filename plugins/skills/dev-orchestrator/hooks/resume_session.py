#!/usr/bin/env python3
"""SessionStart hook for dev-orchestrator (matcher: compact|resume).

After a context compaction or a resumed session, the skill's own
instructions may have been summarized away while its scratchpad survives on
disk. If `.dev/orchestrator.md` in the project shows an unfinished task
(`Phase:` other than `done`), inject a reminder to re-invoke the skill and
resume from that phase. Silent in Task Agents (ORCH_RESULT set), when there
is no scratchpad, and on any error.
"""

import json
import os
import re
import sys

FIELD = re.compile(r"^\s*-\s*(Task-ID|Phase):\s*(\S.*?)\s*$", re.MULTILINE)


def main() -> int:
    if os.environ.get("ORCH_RESULT"):
        return 0
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    path = os.path.join(root, ".dev", "orchestrator.md")
    if not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as f:
        fields = dict(FIELD.findall(f.read(20000)))
    phase = fields.get("Phase", "")
    if not phase or phase.lower().startswith("done") or phase.startswith("<"):
        return 0
    task = fields.get("Task-ID", "unknown")
    context = (
        "<dev-orchestrator-resume>\n"
        f"An unfinished dev-orchestrator task is recorded in .dev/orchestrator.md "
        f"(Task-ID {task}, Phase {phase}). If this session was orchestrating it, "
        "invoke the `dev-orchestrator` skill again now and resume from that phase "
        "(references/context-scratchpad.md -> \"Resuming after an interruption\"); "
        "do not restart the Planner or re-ask answered decisions.\n"
        "</dev-orchestrator-resume>"
    )
    json.dump(
        {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}},
        sys.stdout,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
