"""Tests for the dev-orchestrator hooks: prompt routing, resume and close."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / "plugins" / "skills" / "dev-orchestrator" / "hooks"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


route = load("route_prompt")
close = load("close_session")

SKILL_CALL = '{"type":"tool_use","name":"Skill","input":{"skill":"dev-orchestrator"}}'
SLASH = '{"message":{"content":"<command-name>/dev-orchestrator</command-name>"}}'
EXIT_PLAN = '{"type":"tool_use","name":"ExitPlanMode","input":{}}'


def run_hook(name: str, payload: dict, env: dict | None = None) -> str:
    clean = {k: v for k, v in os.environ.items() if k not in ("ORCH_RESULT", "CLAUDE_PROJECT_DIR")}
    clean.update(env or {})
    out = subprocess.run(
        [sys.executable, str(HOOKS / f"{name}.py")],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=clean,
        timeout=20,
        check=True,
    )
    return out.stdout.strip()


class RoutePatterns(unittest.TestCase):
    ROUTES = [
        "plan the auth refactor",
        "Can you plan the migration?",
        "how about you make a plan for the API?",
        "crea un plan para migrar la base",
        "planifica el refactor de pagos",
        "implement rate limiting, plan it first",
        "We need to plan this out before touching the DB",
        "let's plan out the migration",
        "orchestrate this with task agents",
        "Plan: 1. add prisma schema 2. add the route 3. wire the UI",
        "Here is the plan:\n1. add the schema\n2. add the route",
        "1. add prisma schema\n2. add the endpoint\n3. update the form",
        "- [ ] add schema\n- [ ] add route",
    ]
    SILENT = [
        "build the multi-step form",
        "fix the budget plan screen",
        "agrega el plan premium",
        "what is a plan?",
        "explain the flow",
        "fix the bug, no plan needed",
        "which plan it uses depends on the tier",
        "the premium plan: $10 per month",
        "rename the plan it's on to Pro",
        "/dev-orchestrator do this",
        "fix the typo in the 2.5 release notes",
    ]

    def test_routes(self):
        for prompt in self.ROUTES:
            with self.subTest(prompt=prompt):
                self.assertTrue(route.should_route(prompt, False))

    def test_silent(self):
        for prompt in self.SILENT:
            with self.subTest(prompt=prompt):
                self.assertFalse(route.should_route(prompt, False))

    def test_plan_mode_routes_all_but_questions(self):
        self.assertTrue(route.should_route("add a cache layer", True))
        self.assertFalse(route.should_route("what does this function do?", True))


class RouteSessionState(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "proj"
        (self.root / ".dev").mkdir(parents=True)
        self.transcript = Path(self.tmp.name) / "t.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def routes(self, prompt, transcript=(), phase=None, mode="default"):
        self.transcript.write_text("\n".join(transcript))
        pad = self.root / ".dev" / "orchestrator.md"
        if phase is None:
            pad.unlink(missing_ok=True)
        else:
            pad.write_text(f"## State\n- Task-ID: x\n- Phase: {phase}\n")
        payload = {
            "prompt": prompt,
            "permission_mode": mode,
            "cwd": str(self.root),
            "transcript_path": str(self.transcript),
        }
        return bool(run_hook("route_prompt", payload))

    def test_fresh_session(self):
        self.assertTrue(self.routes("plan the auth refactor"))

    def test_running_task_is_not_restarted(self):
        self.assertFalse(self.routes("plan it again with option 2", [SKILL_CALL], "executing"))

    def test_second_task_after_done_routes(self):
        self.assertTrue(self.routes("plan the billing refactor", [SKILL_CALL], "done"))

    def test_unfinished_scratchpad_from_another_session_routes(self):
        self.assertTrue(self.routes("plan the billing refactor", [], "map"))

    def test_slash_invocation_in_plan_mode(self):
        self.assertFalse(self.routes("ok, option 2", [SLASH], mode="plan"))

    def test_plan_mode_after_exit_plan_mode_routes(self):
        self.assertTrue(self.routes("add a cache layer", [SLASH, EXIT_PLAN], "done", mode="plan"))

    def test_task_agent_is_never_routed(self):
        payload = {"prompt": "plan the auth refactor", "cwd": str(self.root)}
        self.assertEqual(run_hook("route_prompt", payload, {"ORCH_RESULT": "/x.result.md"}), "")


class ResumeHook(unittest.TestCase):
    def test_reminds_only_for_unfinished_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".dev").mkdir()
            pad = Path(tmp) / ".dev" / "orchestrator.md"
            pad.write_text("- Task-ID: 2026-01-01-x\n- Phase: executing\n")
            out = run_hook("resume_session", {"cwd": tmp})
            self.assertIn("2026-01-01-x", json.loads(out)["hookSpecificOutput"]["additionalContext"])
            pad.write_text("- Task-ID: 2026-01-01-x\n- Phase: done\n")
            self.assertEqual(run_hook("resume_session", {"cwd": tmp}), "")


class CloseStatus(unittest.TestCase):
    CASES = {
        "- Status: Complete": "complete",
        "- Status: Complete (owned files only)": "complete",
        "- Status: **Blocked** - needs-file": "blocked",
        "- **Status:** Failed": "failed",
        "- **Status**: Blocked": "blocked",
        "- Status: Complete | Blocked | Failed": "",
        "- Status: Complete|Blocked|Failed": "",
        "- Status: <Complete>": "",
        "- Status: Completed": "",
        "Status Complete": "",
    }

    def test_status_line(self):
        for line, expected in self.CASES.items():
            with self.subTest(line=line):
                match = close.STATUS.search(line)
                self.assertEqual(match.group(1).lower() if match else "", expected)


if __name__ == "__main__":
    unittest.main()
