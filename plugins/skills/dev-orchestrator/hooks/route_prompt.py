#!/usr/bin/env python3
"""UserPromptSubmit hook for dev-orchestrator.

Routes a prompt to the dev-orchestrator skill, without the user invoking it,
when the prompt ASKS FOR WORK that needs a plan: creating a plan, running a
multi-step task, or explicitly orchestrating one. It stays silent for plain
questions and explanations ("explain the flow", "what is a plan?"), for
prompts that refuse a plan ("sin plan"), for slash commands and for the
orchestrator's own Task Agents. In plan mode it routes everything except
plain questions. It only adds context, never blocks; any error exits 0.
"""

import json
import re
import sys
import unicodedata

# Verbs that ask for a plan to be produced, before "plan" (within 40 chars).
_MAKE = (
    r"create|make|write|draft|build|design|prepare|give\s+me|come\s+up\s+with"
    r"|crea|crear|creame|haz|hacer|hazme|arma|armar|armame|genera|generar"
    r"|escribe|escribir|prepara|preparar|preparame|dame|disena|disenar"
    r"|elabora|elaborar|redacta|redactar|necesito|quiero"
)

PLAN_INTENT = re.compile(
    rf"""
      \b({_MAKE})\b[^.?!\n]{{0,40}}\bplan\b
    | \bplan\s+(out|this|it|for\s+(this|the|implementing))\b
    | \bimplementation\s+plan\b
    | \bplan\s+de\s+(trabajo|implementacion|accion|desarrollo)\b
    | \b(planifica|planificar|planificalo|planea|planear|planealo|planeemos)\b
    | \bmulti[-\s]?(step|paso)s?\b
    | \ben\s+varios\s+pasos\b
    | \b(orchestrate|orquesta|orquestar|orquestalo)\s+(this|it|esto|eso|la|el|las|los)\b
    | \b(use|usa|usar|run|corre|ejecuta)\s+(the\s+|el\s+)?(dev[-\s]?orchestrator|orquestador)\b
    | \bdelegate\b[^.?!\n]{{0,30}}\btask\s+agents?\b
    | \btask\s+agents?\b[^.?!\n]{{0,30}}\b(run|ejecuta|lanza)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# The prompt explicitly does not want a plan.
NO_PLAN = re.compile(
    r"\b(sin|without|no)\s+(un\s+|a\s+|el\s+|the\s+)?plan\b"
    r"|\bno\s+(hagas|crees|quiero|necesito)\b[^.?!\n]{0,20}\bplan\b"
    r"|\b(don'?t|do\s+not)\s+(make|create|write|need)\b[^.?!\n]{0,20}\bplan\b",
    re.IGNORECASE,
)

# A plain question or request for an explanation, not for work.
QUESTION_START = re.compile(
    r"^(que|qu[eé]|cual|como|por\s*que|para\s*que|cuando|donde|explica\w*|dime"
    r"|describe|cuentame|muestrame|what|which|how|why|when|where|explain"
    r"|tell\s+me|show\s+me|is|are|does|can\s+you\s+explain)\b",
    re.IGNORECASE,
)
WORK_VERB = re.compile(rf"\b({_MAKE}|implementa\w*|implement|run|ejecuta)\b", re.IGNORECASE)

ROUTING = """<dev-orchestrator-routing>
This prompt asks for planned or multi-step development work{why}. Invoke the
`dev-orchestrator` skill FIRST and follow it; do not plan on your own or use
the built-in Plan/Explore agents. If the prompt contains a plan, the skill
adopts it as is.
</dev-orchestrator-routing>"""


def normalize(text: str) -> str:
    # Strip accents so "planificá", "diseña" and "implementación" match.
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lstrip("¿¡ \t\n\"'").strip()


def is_task_agent(prompt: str, cwd: str) -> bool:
    # Task Agents run in orch-sN worktrees on a brief under .dev/tasks/;
    # they execute their step and must never re-plan.
    return ".dev/tasks/" in prompt or re.search(r"-orch/orch-s\d+", cwd or "") is not None


def is_plain_question(prompt: str) -> bool:
    if not QUESTION_START.match(prompt):
        return False
    # "como armo un plan..." is still a question; "dime y crea un plan" is not.
    head = QUESTION_START.match(prompt).end()
    return WORK_VERB.search(prompt[head:]) is None or prompt.rstrip().endswith("?")


def should_route(prompt: str, in_plan_mode: bool) -> bool:
    text = normalize(prompt)
    if not text or text.startswith("/") or NO_PLAN.search(text):
        return False
    if is_plain_question(text):
        return False
    return in_plan_mode or PLAN_INTENT.search(text) is not None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    prompt = data.get("prompt") or ""
    if is_task_agent(prompt, data.get("cwd") or ""):
        return 0
    in_plan_mode = data.get("permission_mode") == "plan"
    if not should_route(prompt, in_plan_mode):
        return 0
    why = " (the session is in plan mode)" if in_plan_mode else ""
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": ROUTING.format(why=why),
            }
        },
        sys.stdout,
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
