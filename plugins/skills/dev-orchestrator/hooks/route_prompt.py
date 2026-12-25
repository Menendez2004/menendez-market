#!/usr/bin/env python3
"""UserPromptSubmit hook for dev-orchestrator.

Routes a prompt to the dev-orchestrator skill, without the user invoking it,
when the prompt ASKS FOR WORK that needs a development plan: creating a plan,
running a multi-step task, or explicitly orchestrating one. Stays silent for:

- plain questions and explanations ("explain the flow", "what is a plan?"),
- prompts that refuse a plan ("sin plan", "don't make a plan"),
- "plan" as a product word ("the budget plan screen", "el plan premium"),
- slash commands, and the orchestrator's own Task Agents (ORCH_RESULT set),
- a task the skill is already running, so a reply such as "ok, option 2"
  never restarts it: `.dev/orchestrator.md` has a `Phase` other than `done`
  and this session invoked the skill, or (in plan mode, where nothing is on
  disk yet) the skill was invoked after the last `ExitPlanMode`.

It also routes a plan the Lead pastes in ("Plan:" followed by two or more
numbered or checkbox items, whatever they start with, or a list
of two or more numbered or checkbox steps that start with a work verb:
"1. add ... 2. migrate ..."), which the skill adopts as is. A list alone
does not route a fix request ("fix these two bugs: 1. ... 2. ...") or
pasted errors and build output. Once a task
reaches `Phase: done`, the next request routes again.

In plan mode it routes everything except plain questions. It only adds
context, never blocks; any error exits 0.
"""

from __future__ import annotations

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
    | \bplan\s+(?:it|this|that|these)\b(?!\s*['\u2019]|\s+(?:is|was|has|uses|costs|includes)\b)
    | \bplan\s+out\s+(?:the|a|an|our|my|this|that|it|how|everything)\b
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

# A plan the Lead wrote: "Plan:", "here is the plan:", "the plan to fix X:"
# or "our plan for Q1:", followed by a step, a list marker or a line break
# (see has_plan_header for when it counts)...
LEAD_PLAN_HEADER = re.compile(
    r"(?:^|[.!\n]\s*)(?:(?:here'?s|here\s+is|this\s+is|este\s+es|aqui\s+esta)\s+)?"
    r"(?:(?:the|my|our|el|mi|nuestro)\s+)?plan(?:\s+(to|for|para|de)\b[^:\n]{0,80})?"
    r"\s*:\s*(?=$|\n|\d+[.)]\s|[-*]\s|paso\s+1|step\s+1)",
    re.IGNORECASE | re.MULTILINE,
)
# Any list item after a header, bullets included; inline "1. a 2. b" too.
_ANY_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*](?:\s*\[[ xX]\])?)\s+(\S[^\n]*)", re.MULTILINE)
_INLINE_ITEM = re.compile(r"\s+(?=\d+[.)]\s)")
# Numbered or checkbox items only, not plain bullets.
_STEP_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*]\s*\[[ xX]\])\s+\S", re.MULTILINE)
# ...or a list of steps: numbered or checkbox lines, at least two of them
# starting with a work verb. Bug lists ("1. total shows NaN") and build
# output ("1) src/a.ts") do not.
LIST_ITEM = re.compile(
    r"^\s*(?:\d+[.)]|[-*]\s*\[[ xX]\]|(?:step|paso)\s+\d+\s*[:.)-])\s+(\S[^\n]*)",
    re.IGNORECASE | re.MULTILINE,
)
STEP_VERB = re.compile(
    r"(?:add|create|implement|migrate|build|write|update|refactor|move|rename|remove"
    r"|delete|replace|extract|introduce|wire|set\s+up|setup|configure|integrate|define"
    r"|expose|split|convert|port|generate|deprecate|drop|install|upgrade|document"
    r"|connect|hook\s+up|design|scaffold|seed|enable|support|ship|launch|release|roll\s+out"
    r"|agrega|agregar|anade|anadir|crea|crear|implementa|implementar|migra|migrar"
    r"|mueve|mover|renombra|renombrar|elimina|eliminar|borra|borrar|reemplaza"
    r"|reemplazar|extrae|extraer|configura|configurar|integra|integrar|define|definir"
    r"|actualiza|actualizar|refactoriza|refactorizar|conecta|conectar|genera|generar"
    r"|escribe|escribir|instala|instalar|documenta|documentar|divide|dividir"
    r"|convierte|convertir|disena|disenar|habilita|habilitar|lanza|lanzar|publica|publicar"
    r"|entrega|entregar|saca|sacar)\b",
    re.IGNORECASE,
)
# A list is not a plan when the prompt starts by asking to fix or debug
# something, or carries an error, a stack trace or tool output. Describing
# a bug before the steps ("To stop the sync crashes: 1. add retry ...")
# does not stop a list from routing: its items still need work verbs, and
# bug-report labels ("Steps:", "Expected:") are not taken as scopes.
FIX_START = re.compile(
    r"^(?:please\s+|por\s+favor\s+)?(?:fix|debug|why|arregla|corrige|depura|repara|por\s*que)\b",
    re.IGNORECASE,
)
ERROR_MARKERS = re.compile(
    r"Traceback \(most recent call last\)|\b\w*(?:Error|Exception)\b:|\berror\s+TS\d+"
    r"|^\s+at\s+\S+.*:\d+(?::\d+)?\)?$|\bnpm\s+ERR!|\bFAILED\b|\bpanicked\s+at\b",
    re.MULTILINE,
)


# Markdown emphasis and code marks around a step ("**Add** schema", "`add`").
_MARKUP = re.compile(r"[*_`~]+")
# A short scope before the verb: "auth module: add JWT", "api/users: crea ...".
_SCOPE = re.compile(r"^([\w./ -]{1,30}):\s+")
# Bug-report labels are not scopes: "Steps: add an expense", "Expected: update".
_REPORT_LABEL = re.compile(
    r"^(?:steps?(?:\s+to\s+reproduce)?|repro(?:duce)?|expected|actual|observed|result|outcome"
    r"|pasos?|reproducir|esperado|actual|observado|resultado)$",
    re.IGNORECASE,
)

# Words a feature or pricing list starts with ("support CSV export",
# "enable dark mode", "incluye 3 usuarios"). Under a plan header they do
# not make the list a dev plan.
FEATURE_VERB = re.compile(
    r"(?:support|supports|enable|enables|include|includes|allow|allows|offer|offers|provide|provides"
    r"|get|gets|unlock|unlocks|soporta|soportar|habilita|habilitar|incluye|incluir|permite|permitir"
    r"|ofrece|ofrecer|da|dar|desbloquea|desbloquear)\b",
    re.IGNORECASE,
)
# "Step 1: add ...", "Paso 2 - crea ..." before the verb.
_STEP_NUMBER = re.compile(r"^(?:step|paso)\s+\d+\s*[:.)-]?\s*", re.IGNORECASE)


def starts_with_verb(item: str, features_count: bool = True) -> bool:
    item = _STEP_NUMBER.sub("", _MARKUP.sub("", item).strip())
    scope = _SCOPE.match(item)
    if not STEP_VERB.match(item) and scope and not _REPORT_LABEL.match(scope.group(1).strip()):
        item = item[scope.end():]
    return STEP_VERB.match(item) is not None and (features_count or FEATURE_VERB.match(item) is None)


def is_step_list(text: str) -> bool:
    if FIX_START.match(text) or ERROR_MARKERS.search(text):
        return False
    items = LIST_ITEM.findall(text)
    # Two steps with a work verb, and not only feature words ("1. support
    # offline mode 2. support CSV export" is a feature list).
    return (
        len(items) >= 2
        and sum(starts_with_verb(item) for item in items) >= 2
        and any(starts_with_verb(item, features_count=False) for item in items)
    )


def has_plan_header(text: str) -> bool:
    # "plan to/para ...:" states an intent and routes as it is. Under a
    # bare "Plan:", two or more numbered or checkbox items route whatever
    # words they start with, since steps are often noun phrases
    # ("1. Prisma schema 2. Auth module with JWT"). Otherwise a bare
    # "Plan:" or "plan for/de ...:" is also how budgets, pricing and feature
    # lists read ("Plan:\n- comida 200"), so at least one step after it must
    # start with a work verb that is not a feature word. Without list
    # markers, its lines are the steps ("Plan:\nadd the schema, then the route").
    for header in LEAD_PLAN_HEADER.finditer(text):
        qualifier = (header.group(1) or "").lower()
        if qualifier in ("to", "para"):
            return True
        rest = _INLINE_ITEM.sub("\n", text[header.end():])
        if not qualifier and len(_STEP_ITEM.findall(rest)) >= 2:
            return True
        steps = _ANY_ITEM.findall(rest) or [line for line in rest.splitlines() if line.strip()]
        if any(starts_with_verb(step, features_count=False) for step in steps):
            return True
    return False


def is_lead_plan(text: str) -> bool:
    return has_plan_header(text) or is_step_list(text)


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

SKILL_NAMES = {"dev-orchestrator", "dev-orchestrator:dev-orchestrator"}
# A slash command is recorded as a user message whose text begins with the
# command tags; the name tag must be among them, not quoted further down.
SLASH_COMMAND = re.compile(
    r"\A\s*(?:<command-(?:message|args)>[^<]*</command-(?:message|args)>\s*)*"
    r"<command-name>/?(?:dev-orchestrator:)?dev-orchestrator</command-name>"
)
# Lines without these bytes are skipped without parsing them as JSON.
_NEEDLES = (b"dev-orchestrator", b"ExitPlanMode")
PHASE = re.compile(r"^\s*-\s*Phase:\s*(\S.*?)\s*$", re.MULTILINE)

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


def unfinished_task(root: str) -> bool:
    # The scratchpad of the active task; `Phase: done` (or none) means free.
    path = os.path.join(root, ".dev", "orchestrator.md")
    if not root or not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8", errors="replace") as f:
        match = PHASE.search(f.read(20000))
    phase = match.group(1).lower() if match else ""
    return bool(phase) and not phase.startswith(("done", "<"))


def _blocks(message: dict) -> list:
    content = message.get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return content if isinstance(content, list) else []


def classify(entry: dict) -> str:
    # "invoked" for a real Skill tool call or a typed /dev-orchestrator,
    # "exited" for an ExitPlanMode call, "" for anything else (tool results,
    # pasted text or docs that merely mention the skill).
    message = entry.get("message")
    if not isinstance(message, dict):
        return ""
    kind = entry.get("type") or message.get("role")
    for block in _blocks(message):
        if not isinstance(block, dict):
            continue
        if kind == "assistant" and block.get("type") == "tool_use":
            name = block.get("name")
            if name == "ExitPlanMode":
                return "exited"
            skill = (block.get("input") or {}).get("skill")
            if name == "Skill" and skill in SKILL_NAMES:
                return "invoked"
        elif kind == "user" and block.get("type") == "text":
            if SLASH_COMMAND.match(block.get("text") or ""):
                return "invoked"
    return ""


def last_offsets(transcript_path: str) -> tuple[int, int]:
    # Line numbers of the last skill invocation and the last ExitPlanMode
    # call in the transcript (-1 when absent). Streams it line by line and
    # parses only the lines that can match, so a long session stays fast.
    invoked = exited = -1
    if not transcript_path or not os.path.isfile(transcript_path):
        return invoked, exited
    with open(transcript_path, "rb") as f:
        for number, line in enumerate(f):
            if not any(needle in line for needle in _NEEDLES):
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            found = classify(entry) if isinstance(entry, dict) else ""
            if found == "invoked":
                invoked = number
            elif found == "exited":
                exited = number
    return invoked, exited


def skill_already_running(root: str, transcript_path: str, in_plan_mode: bool) -> bool:
    # The cheap scratchpad check comes first: outside plan mode with no
    # unfinished task the answer is False whatever the transcript says, so a
    # long transcript is not read on every routed prompt.
    has_task = unfinished_task(root)
    if not has_task and not in_plan_mode:
        return False
    invoked, exited = last_offsets(transcript_path)
    if invoked < 0:
        return False
    if has_task:
        return True
    # Plan mode keeps the task's state in the conversation, not on disk.
    return in_plan_mode and invoked > exited


def is_plain_question(text: str) -> bool:
    return QUESTION_START.match(text) is not None and WORK_REQUEST.search(text) is None


def should_route(prompt: str, in_plan_mode: bool) -> bool:
    text = normalize(prompt)
    if not text or text.startswith("/") or NO_PLAN.search(text):
        return False
    if is_plain_question(text):
        return False
    return in_plan_mode or PLAN_INTENT.search(text) is not None or is_lead_plan(text)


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
    root = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    if skill_already_running(root, data.get("transcript_path") or "", in_plan_mode):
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
