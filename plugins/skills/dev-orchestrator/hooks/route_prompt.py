#!/usr/bin/env python3
"""UserPromptSubmit hook for dev-orchestrator.

Routes a prompt to the dev-orchestrator skill, without the user invoking it,
when the prompt ASKS FOR WORK that needs a development plan: creating a plan,
running a multi-step task, or explicitly orchestrating one. Stays silent for:

- plain questions and explanations ("explain the flow", "what is a plan?"),
- prompts that refuse a plan ("sin plan", "don't make a plan"),
- "plan" as a product word ("the budget plan screen", "el plan premium"),
- slash commands, and the orchestrator's own Task Agents (ORCH_RESULT set),
- sessions where the skill is already running (found in the transcript), so
  a reply such as "ok, option 2" never restarts it.

In plan mode it routes everything except plain questions. It only adds
context, never blocks; any error exits 0.
"""

import json
import os
import re
import sys
import unicodedata

# Verbs that ask for a plan to be produced.
_MAKE = (
    r"create|make|write|draft|build|design|prepare|give\s+me|come\s+up\s+with|put\s+together"
    r"|crea|crear|creame|haz|hacer|hazme|arma|armar|armame|genera|generar|generame"
    r"|escribe|escribir|prepara|preparar|preparame|dame|disena|disenar"
    r"|elabora|elaborar|elaborame|redacta|redactar|traza|trazar"
)
# Words allowed between the verb and "plan": articles and plan adjectives
# only, so "build the budget plan screen" (a product noun) does not match.
_ARTICLE = r"(?:me\s+|us\s+|nos\s+)?(?:a|an|the|un|una|el|mi|my|our|nuestro)?\s*"
_PLAN_ADJ = (
    r"(?:(?:detailed|full|complete|step[-\s]by[-\s]step|implementation|work|action|dev|development"
    r"|technical|migration|refactor(?:ing)?|rollout|detallado|completo|tecnico|paso\s+a\s+paso)\s+)?"
)
# What may follow "plan" when it is a dev plan: end, punctuation, a purpose,
# or a dev kind ("plan de implementacion").
_PLAN_TAIL = (
    r"(?=\s*$|\s*[.,:;!?)]|\s+(?:for|to|on|of\s+how|that|para|que|sobre|antes|before)\b"
    r"|\s+(?:de|del)\s+(?:trabajo|implementacion|accion|desarrollo|migracion|refactor\w*|ataque)\b)"
)

PLAN_INTENT = re.compile(
    rf"""
      \b(?:{_MAKE})\s+{_ARTICLE}{_PLAN_ADJ}plan\b{_PLAN_TAIL}
    | \b(?:necesito|quiero|need|want)\s+(?:un|una|a|an)\s+{_PLAN_ADJ}plan\s+(?:para|to|for)\b
    | ^(?:please\s+|por\s+favor\s+)?plan\s+(?:out\s+)?(?:the|a|an|our|my|this|how)\b
    | \b(?:can|could|would|will)\s+you\s+(?:please\s+)?(?:plan|make\s+a\s+plan|create\s+a\s+plan)\b
    | \b(?:puedes|podrias)\s+(?:planificar|planear|hacer\s+un\s+plan|crear\s+un\s+plan|armar\s+un\s+plan)\b
    | \bhow\s+about\s+(?:you\s+)?(?:make|create|draft)\s+a\s+plan\b
    | \bimplementation\s+plan\b
    | \bplan\s+de\s+(?:trabajo|implementacion|accion|desarrollo|migracion)\b
    | \b(?:planifica|planificar|planificalo|planea|planear|planealo|planeemos)\b
    | \bmulti[-\s]?step\s+(?:task|change|refactor|feature|implementation|plan|work|migration)\b
    | \b(?:tarea|cambio|refactor|implementacion|migracion)\s+(?:de|en)\s+varios\s+pasos\b
    | \b(?:orchestrate|orquesta|orquestar|orquestalo)\s+(?:this|it|esto|eso|la|el|las|los)\b
    | \b(?:use|usa|usar|run|corre|ejecuta)\s+(?:the\s+|el\s+)?(?:dev[-\s]?orchestrator|orquestador)\b
    | \bdelegate\b[^.?!\n]{{0,30}}\btask\s+agents?\b
    | \btask\s+agents?\b[^.?!\n]{{0,30}}\b(?:run|ejecuta|lanza)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# The prompt explicitly does not want a plan.
NO_PLAN = re.compile(
    r"\b(?:sin|without|no)\s+(?:un\s+|a\s+|el\s+|the\s+)?plan\b"
    r"|\bno\s+(?:hagas|crees|quiero|necesito)\b[^.?!\n]{0,20}\bplan\b"
    r"|\b(?:don'?t|do\s+not)\s+(?:make|create|write|need)\b[^.?!\n]{0,20}\bplan\b",
    re.IGNORECASE,
)

# A question or request for an explanation. It is a plain question unless it
# also asks for work ("how about you make a plan...?").
QUESTION_START = re.compile(
    r"^(?:que|cual|como|por\s*que|para\s*que|cuando|donde|explica\w*|dime|describe"
    r"|cuentame|muestrame|what|which|how|why|when|where|explain|tell\s+me|show\s+me"
    r"|is|are|does|can\s+you\s+explain)\b",
    re.IGNORECASE,
)
WORK_REQUEST = re.compile(
    rf"\b(?:{_MAKE})\s+{_ARTICLE}{_PLAN_ADJ}plan\b|\bhow\s+about\s+(?:you\s+)?(?:make|create|draft)\b",
    re.IGNORECASE,
)

SKILL_INVOKED = re.compile(rb'"skill"\s*:\s*"(?:dev-orchestrator:)?dev-orchestrator"')

ROUTING = """<dev-orchestrator-routing>
This prompt asks for planned or multi-step development work{why}. If the
dev-orchestrator skill is already running in this session, continue it
from its current phase; do not restart it or the Planner. Otherwise invoke
the `dev-orchestrator` skill FIRST and follow it; it has priority over
other planning or process skills (brainstorming, writing-plans, ...). If
the prompt contains a plan, the skill adopts it as is.
</dev-orchestrator-routing>"""


def normalize(text: str) -> str:
    # Strip accents so "planificá", "diseña" and "implementación" match.
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lstrip("¿¡ \t\n\"'").strip()


def is_task_agent(cwd: str) -> bool:
    # Task Agents are launched with ORCH_RESULT set and run in orch-sN
    # worktrees; they execute their step and must never re-plan.
    return bool(os.environ.get("ORCH_RESULT")) or re.search(r"-orch/orch-s\d+", cwd or "") is not None


def skill_already_running(transcript_path: str) -> bool:
    # Best effort: the transcript records every Skill tool call.
    if not transcript_path or not os.path.isfile(transcript_path):
        return False
    with open(transcript_path, "rb") as f:
        tail = b""
        while chunk := f.read(1 << 20):
            if SKILL_INVOKED.search(tail + chunk):
                return True
            tail = chunk[-200:]
    return False


def is_plain_question(text: str) -> bool:
    return QUESTION_START.match(text) is not None and WORK_REQUEST.search(text) is None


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
    if is_task_agent(data.get("cwd") or ""):
        return 0
    in_plan_mode = data.get("permission_mode") == "plan"
    if not should_route(data.get("prompt") or "", in_plan_mode):
        return 0
    if skill_already_running(data.get("transcript_path") or ""):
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
