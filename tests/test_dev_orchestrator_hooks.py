"""Tests for the dev-orchestrator hooks: prompt routing, resume and close."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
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

def assistant_tool(name: str, tool_input: dict) -> str:
    block = {"type": "tool_use", "id": "t1", "name": name, "input": tool_input}
    return json.dumps({"type": "assistant", "message": {"role": "assistant", "content": [block]}})


def user_text(text: str) -> str:
    return json.dumps({"type": "user", "message": {"role": "user", "content": text}})


def tool_result(text: str) -> str:
    block = {"type": "tool_result", "tool_use_id": "t1", "content": text}
    return json.dumps({"type": "user", "message": {"role": "user", "content": [block]}})


SKILL_CALL = assistant_tool("Skill", {"skill": "dev-orchestrator"})
SLASH = user_text(
    "<command-message>dev-orchestrator</command-message>\n"
    "<command-name>/dev-orchestrator</command-name>\n<command-args>plan it</command-args>"
)
EXIT_PLAN = assistant_tool("ExitPlanMode", {"plan": "..."})
MENTION_IN_TOOL_RESULT = tool_result("docs: type <command-name>/dev-orchestrator</command-name> to start")
MENTION_IN_PASTE = user_text("the README says: <command-name>/dev-orchestrator</command-name> starts it")
MENTION_IN_READ = assistant_tool("Read", {"file_path": "/x/dev-orchestrator/SKILL.md"})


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
        "1. agrega el esquema de prisma\n2. crea el endpoint",
        "Do this:\n1) migrate the users table\n2) update the API\n3) the docs",
        "1. **Add** schema\n2. **Create** the route",
        "1. `add` the schema\n2. _wire_ the form",
        "1. auth module: add JWT\n2. api/users: create the endpoint",
        "1. add a bug tracker page\n2. wire the bug list to the API",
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
        "fix these two bugs:\n1. total shows NaN\n2. sync button disabled offline",
        "1. total shows NaN\n2. sync button disabled offline",
        "build failed:\n1) src/a.ts\n2) src/b.ts\n3) src/c.ts",
        "1. add the schema\n2. add the route\nTypeError: cannot read properties of undefined",
        "why does this fail?\n1. add item\n2. remove item",
        "arregla esto:\n1. agrega validacion\n2. crea el test",
        "1. auth module: total shows NaN\n2. **sync** button disabled",
        # A plan pasted next to an error is skipped on purpose; /dev-orchestrator still works.
        "Error: sync failed\n1. add retry\n2. add backoff",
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


class BugReportsVsFixPlans(unittest.TestCase):
    """A bug report must not route; a plan to fix a bug must."""

    BUG_REPORTS = [
        "the expense list is broken:\n1. Steps: add an expense offline\n2. Expected: update the total",
        "bug report\n1. Repro: create a tx\n2. Actual: delete fails silently",
        "1. Steps: add an expense offline\n2. Expected: update the total",
        "el total esta roto:\n1. Pasos: agrega un gasto\n2. Esperado: actualiza el total",
        "the sync crashes:\n1. open the app offline\n2. the total is NaN",
    ]
    FIX_PLANS = [
        "To stop the sync crashes:\n1. add retry with backoff\n2. add an idempotencyKey index",
        "Here is the plan to fix the offline bug:\n1. add a sync queue\n2. update the Dexie schema",
        "el sync falla, hay que:\n1. agrega reintentos\n2. crea un indice",
        "the offline bug: we need to\n1. add a sync queue\n2. migrate the Dexie schema",
        # "plan to/para ...:" routes even when no step starts with a verb...
        "The plan to fix the offline bug:\n1. sync queue\n2. Dexie schema v3",
        "Plan para el bug offline:\n1. cola de sync\n2. esquema Dexie v3",
        # ...and "plan for/de ...:" once one step does.
        "The plan for the offline bug:\n1. add a sync queue\n2. Dexie schema v3",
        "Our plan for Q1: 1. ship webhooks 2. CSV export",
        "El plan de Q1:\n- lanzar webhooks\n- exportar CSV",
        "Plan:\n1. add retry\n2. fix crash on sync",
    ]

    def test_bug_reports_do_not_route(self):
        for prompt in self.BUG_REPORTS:
            with self.subTest(prompt=prompt):
                self.assertFalse(route.should_route(prompt, False))

    def test_fix_plans_route(self):
        for prompt in self.FIX_PLANS:
            with self.subTest(prompt=prompt):
                self.assertTrue(route.should_route(prompt, False))


class ProductPlansVsDevPlans(unittest.TestCase):
    """A product or pricing plan is content, not a dev plan."""

    PRODUCT_PLANS = [
        "the plan for premium users:\n- 50 tx per month\n- CSV export",
        "El plan de presupuesto:\n- comida 200\n- transporte 80",
        "The plan for the offline bug:\n1. sync queue\n2. Dexie schema v3",
        "the premium plan: $10 per month",
        "el plan premium: incluye 3 usuarios",
    ]

    def test_product_plans_do_not_route(self):
        for prompt in self.PRODUCT_PLANS:
            with self.subTest(prompt=prompt):
                self.assertFalse(route.should_route(prompt, False))


class RoutingCorpus(unittest.TestCase):
    """Realistic prompts, both ways: dev plans and requests that must route,
    and budgets, pricing, feature lists, bug reports and chat that must not."""

    ROUTES = [
        'Plan:\n- add the expenses table\n- wire the form',
        'Plan:\nadd the schema, then the route',
        'Plan: step 1 add the schema, step 2 wire the API',
        'Plan:\n1. Step 1: create the migration\n2. Step 2: update the service',
        'plan:\n- [ ] migrate users\n- [ ] update API',
        "Here's my plan:\n1. refactor the sync service\n2. add tests for it",
        'Our plan for Q1:\n- ship webhooks\n- add CSV export',
        'El plan de trabajo:\n- crea la tabla\n- conecta el formulario',
        'Plan de implementacion:\n1. esquema\n2. endpoint',
        'plan para la migracion:\n1. backup\n2. migrar datos',
        '1. enable RLS on expenses\n2. add an index on user_id',
        '1. add a budgets table\n2. expose GET /budgets\n3. build the budgets screen',
        "implement the webhooks feature, it's a multi-step change",
        'crea un plan para el modulo de presupuestos',
        'necesito un plan para migrar a Postgres',
        'can you plan the offline sync?',
        'I want to add auth. Plan it first.',
        'orchestrate this: add webhooks and the admin panel',
        'usa el orquestador para esto',
        'The plan for the auth module:\n1. add JWT\n2. guard the routes',
        'Plan:\n1. **Add** prisma schema\n2. `create` the route',
        'Para arreglar el sync, el plan:\n1. agrega reintentos\n2. agrega backoff',
        'PLAN:\n1. ADD the schema\n2. WIRE the form',
        'Plan :\n- add retries\n- add backoff',
        'plan:\r\n- add retries\r\n- add backoff',
        'Plan:\n* add the table\n* update the API',
        'Plan:\n  1. add the table\n  2. update the API',
        'the plan for the premium tier:\n- support CSV export\n- add a billing webhook',
        '1. enable RLS\n2. support pagination in GET /tx\n3. add an index',
        'El plan de Q2:\n1. migrar a Postgres\n2. agregar indices',
        'Este es el plan:\n1. crea el modelo\n2. crea la vista',
        'Aquí está el plan:\n- refactoriza el servicio\n- actualiza los tipos',
        'Tareas:\n- [ ] add the migration\n- [x] update the docs',
        'Do these:\n1. Add the expenses table.\n2. Create the endpoint.',
        '1. Implementar el login\n2. Conectar con la API',
        'step 1: add the schema\nstep 2: add the route',
        # Noun-style steps under a bare "Plan:" header (routed in 1.11.2).
        'Plan:\n1. Prisma schema for transactions\n2. Auth module with JWT',
        'Plan:\n- [ ] Prisma schema\n- [ ] JWT auth module',
        'Plan: 1. Prisma schema 2. Auth module with JWT',
    ]
    SILENT = [
        'Plan:\n- comida 200\n- transporte 80',
        'Plan:\n- Basic $5\n- Pro $10',
        'the plan for premium users:\n- support CSV export\n- enable dark mode',
        'the plan for premium users:\n- includes 50 tx\n- unlocks CSV export',
        'El plan premium:\n- incluye 3 usuarios\n- permite exportar CSV',
        'Plan: Pro\nPrice: $10',
        'my plan: sleep early',
        'Plan:\n- 3 users\n- 10 GB',
        'plan de presupuesto:\n- comida 200\n- transporte 80',
        "what's the plan for tomorrow?",
        'rename the Plan model to Subscription',
        'add a plan selector to the pricing page',
        'the plan field is null on signup',
        'fix the plan upgrade button',
        '1. support offline mode\n2. support CSV export',
        'pricing:\n1. Basic $5\n2. Pro $10',
        'Features of the Pro plan:\n- enable dark mode\n- include CSV export',
        'git log:\n1) a1b2 add schema\n2) c3d4 add route',
        'TODO from the meeting:\n- talk to design\n- check budget',
        'list the files:\n1. src/a.ts\n2. src/b.ts',
        'the user said:\n1. it crashes\n2. it is slow',
        'explain this plan:\n1. add X\n2. add Y',
        'why does step 2 fail?\n1. add item\n2. remove item',
        'thanks! that worked',
        'ok, option 2',
        'Plan B is to use Redis',
        'plan premium: 10 USD',
        'Plan:\n- support CSV\n- enable dark mode',
        'Plan:\n- Free: 3 users\n- Pro: 10 users',
        'El plan de presupuesto mensual:\n1. comida: 200\n2. transporte: 80',
        'the plan for premium users: 50 tx per month, CSV export',
        'Plan premium:\n- incluye CSV\n- permite 10 usuarios',
        'my plan for the weekend:\n- hike\n- read',
        'Plan:\n- Monday: gym\n- Tuesday: rest',
        '1. Steps: open the app\n2. Expected: it loads',
        'fix it:\n1. add a null check\n2. add a test',
        'debug this:\n1. add logs\n2. run it',
        'TypeError: x is undefined\n1. add a guard\n2. add a default',
        'what should the plan be?\n1. add X\n2. add Y',
        'can you explain this plan:\n1. add X\n2. add Y',
        "don't make a plan, just:\n1. add X\n2. add Y",
        'sin plan:\n1. agrega X\n2. agrega Y',
        'the plan: tbd',
        'plan field:\n- name\n- price',
        'Plans table columns:\n- id\n- name',
    ]

    def test_routes(self):
        for prompt in self.ROUTES:
            with self.subTest(prompt=prompt):
                self.assertTrue(route.should_route(prompt, False))

    def test_silent(self):
        for prompt in self.SILENT:
            with self.subTest(prompt=prompt):
                self.assertFalse(route.should_route(prompt, False))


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

    def test_mentions_are_not_invocations(self):
        for mention in (MENTION_IN_TOOL_RESULT, MENTION_IN_PASTE, MENTION_IN_READ):
            with self.subTest(mention=mention[:60]):
                self.assertTrue(self.routes("plan the billing refactor", [mention], "executing"))

    def test_long_transcript_stays_fast(self):
        filler = tool_result("x" * 2000)
        lines = [SKILL_CALL] + [filler] * 25000  # about 50 MB
        start = time.monotonic()
        self.assertFalse(self.routes("plan it again with option 2", lines, "executing"))
        self.assertLess(time.monotonic() - start, 5)

    def test_transcript_not_read_without_task_or_plan_mode(self):
        calls = []
        original = route.last_offsets
        route.last_offsets = lambda path: calls.append(path) or (0, -1)
        try:
            self.assertFalse(route.skill_already_running(str(self.root), str(self.transcript), False))
        finally:
            route.last_offsets = original
        self.assertEqual(calls, [])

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
