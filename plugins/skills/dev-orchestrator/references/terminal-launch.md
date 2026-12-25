# Launching Task Agents in the user's terminal

In multi-agent mode every Task Agent runs as an independent CLI session in a
**new terminal tab/window/pane of the terminal the user is actually using**,
so the Lead can watch and interact with each step where they already work.

## 1. Naming (mandatory)

```
orch-s[N]-[short-name]
```

- `[N]`: the plan step number (1-based, no padding).
- `[short-name]`: 1-2 words from the step title, lowercase kebab-case,
  ASCII only, max ~10 chars, so the whole name stays around 10-15 chars and
  fits in a tab title. Examples: `orch-s1-auth`, `orch-s3-migrate`.
- Use the same name for the terminal title, the brief file
  (`.dev/tasks/<task-id>/step-[N]-[short-name].md`), the result file and the
  scratchpad entry.

## 2. Detect the user's terminal

Inspect the environment of the Orchestrator's own shell, **in this order**
(multiplexers first, because they run inside another terminal and are what
the user is really interacting with):

| Check | Terminal |
| --- | --- |
| `$TMUX` set | tmux |
| `$ZELLIJ` set | Zellij |
| `$KITTY_WINDOW_ID` set | kitty |
| `$WEZTERM_PANE` set or `$TERM_PROGRAM=WezTerm` | WezTerm |
| `$TERM_PROGRAM=iTerm.app` | iTerm2 |
| `$TERM_PROGRAM=Apple_Terminal` | macOS Terminal |
| `$TERM_PROGRAM=vscode` | VS Code / Cursor integrated terminal |
| `$TERM_PROGRAM=ghostty` | Ghostty |
| `$WSL_DISTRO_NAME` set and `command -v wt.exe` succeeds | WSL inside Windows Terminal (check **before** Windows Terminal) |
| `$WT_SESSION` set (native Windows shell, not WSL) | Windows Terminal |
| `$KONSOLE_VERSION` set | Konsole |
| `$GNOME_TERMINAL_SCREEN` set | GNOME Terminal |
| `$ALACRITTY_WINDOW_ID` / `$ALACRITTY_SOCKET` set | Alacritty |

A quick probe:

```bash
env | grep -E '^(TMUX|ZELLIJ|KITTY_WINDOW_ID|WEZTERM_PANE|TERM_PROGRAM|WT_SESSION|WSL_DISTRO_NAME|KONSOLE_VERSION|GNOME_TERMINAL_SCREEN|ALACRITTY_(WINDOW_ID|SOCKET))='
command -v wt.exe
```

WSL does not pass `WT_SESSION`, `TERM_PROGRAM` or `TMUX` from Windows by
default, so a WSL shell otherwise matches nothing and falls back to a
detached tmux session. `$WSL_DISTRO_NAME` plus `wt.exe` on `PATH` is the
reliable signal.

Record the detected terminal in the scratchpad (`## Environment`) once, and
reuse it for every step. If detection is ambiguous, ask the Lead once
(plain question, not an escalation) which terminal to use.

## 3. Launch command per terminal

Shared variables (run from the project root, after creating the step's
worktree, `references/worktrees.md` section 4):

```bash
ROOT="$(git rev-parse --show-toplevel)"          # absolute
TASK_DIR="$ROOT/.dev/tasks/2026-11-29-ratelimit" # ALWAYS absolute, never .dev/...
NAME="orch-s2-ratelimit"
DIR="$WTROOT/$NAME"                      # the step's worktree; "$ROOT" if worktrees are off
BRIEF="$TASK_DIR/step-2-ratelimit.md"
RESULT="$TASK_DIR/step-2-ratelimit.result.md"
SETTINGS="$WTROOT/_settings-s2.json"     # outside .dev/ and outside every worktree, read-only
MODE="auto"                              # from ## Environment: auto, or acceptEdits as the fallback
CMD="ORCH_RESULT='$RESULT' claude 'Read $BRIEF and execute it exactly as written.' --model opus --effort high --permission-mode $MODE --settings '$SETTINGS' --add-dir '$ROOT/.dev'; exit 0"
```

Every path in `CMD` must be absolute. The Task Agent starts in `DIR`, and
its worktree has no `.dev/` (the snapshot leaves it out), so a relative
`.dev/tasks/...` path would resolve inside the worktree: the brief and
settings would not be found, the result would land in the worktree (the
wait loop in `ROOT` never sees it, the close hook never fires, and the
step's patch would contain `.dev/` paths and fail the ownership check).
Check before launching: `case "$TASK_DIR" in /*) ;; *) echo "TASK_DIR not absolute"; exit 1;; esac`.

### Permissions: nobody answers prompts in a Task Agent's tab

A Task Agent that stops on a permission prompt looks like silence to the
Orchestrator until the wait times out. So every terminal Task Agent starts
in **auto mode** (`--permission-mode auto`: Claude Code approves or blocks
each action itself, so nothing waits on a person) with
`--settings "$WTROOT/_settings-s<N>.json"`, which the Orchestrator writes
for each step right before launching it (`<RESULT>` is that step's
absolute result path). Its `deny` rules apply in auto mode too, so the git
and file limits below hold whatever auto mode would decide.

**Checking auto mode is available, once per task**, before the first
launch:

```bash
claude --help 2>/dev/null | grep -A4 -- '--permission-mode' | grep -qw auto && MODE=auto || MODE=acceptEdits
```

- `auto` listed -> `MODE=auto`. Record `Task Agent permissions: auto +
  allowlist` in `## Environment` and use it for every step of the task.
- Not listed (an older Claude Code) -> `MODE=acceptEdits` (file edits need
  no approval; the allowlist covers the rest). Record it and tell the Lead
  in one line that auto mode is not available in their Claude Code, so
  Task Agents use `acceptEdits`.
- Auto mode can also be turned off for an account or organization even
  when the CLI lists it. On the first launch, tell the Lead to watch the
  first tab (as for folder trust, below): if it says auto mode is not
  available, or the session stops on a permission prompt, switch the task
  to `acceptEdits`, record it, and relaunch that step.

```json
{
  "permissions": {
    "allow": [
      "Read", "Grep", "Glob", "Agent",
      "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)", "Bash(git show:*)",
      "Bash(ls:*)", "Bash(cat:*)", "Bash(head:*)", "Bash(tail:*)", "Bash(wc:*)",
      "Bash(grep:*)", "Bash(rg:*)", "Bash(find:*)", "Bash(command -v:*)", "Bash(graphify:*)",
      "Bash(mv '<RESULT>.tmp' '<RESULT>')"
    ],
    "deny": [
      "Bash(git commit:*)", "Bash(git push:*)", "Bash(git add:*)", "Bash(git rm:*)",
      "Bash(git checkout:*)", "Bash(git switch:*)", "Bash(git restore:*)",
      "Bash(git reset:*)", "Bash(git clean:*)", "Bash(git stash:*)",
      "Bash(git rebase:*)", "Bash(git merge:*)", "Bash(git cherry-pick:*)",
      "Bash(git revert:*)", "Bash(git apply:*)", "Bash(git am:*)",
      "Bash(git branch:*)", "Bash(git tag:*)", "Bash(git worktree:*)",
      "Bash(rm -rf:*)",
      "Edit(//<WTROOT>/_settings-*.json)", "Write(//<WTROOT>/_settings-*.json)"
    ]
  }
}
```

- `mv` is allowed for exactly one command: renaming this step's own
  result into place. Any other `mv` falls back to a permission prompt,
  which the Task Agent's rules never need.
- **The file cannot be changed by the agents it governs.** It lives in
  `WTROOT`, outside `.dev/` (the `--add-dir`) and outside every worktree,
  so neither mode treats it as the agent's own file; the Orchestrator makes it read-only
  (`chmod a-w`) after writing it, and the deny list blocks `Edit`/`Write`
  on it (`//<WTROOT>` is the absolute `WTROOT` with an extra leading `/`:
  in permission rules `//` marks an absolute path, a single `/` is
  relative to the settings file). With worktrees off, the Orchestrator still
  creates `WTROOT` to hold these files. To rewrite one (a relaunch),
  `chmod u+w` it first; remove them with the worktrees at the end
  (`references/worktrees.md` section 8).

- Add to `allow` only read-only commands the project needs (for example a
  code generator the plan calls for); never add tests or checks, which Task
  Agents do not run.
- The Lead can choose another mode at the mandatory pause (for example
  `acceptEdits` even where auto mode is available). Record it in
  `## Environment` as `Task Agent permissions:`. Never use
  `bypassPermissions` unless the Lead asks for it by name.
- **Folder trust.** Each worktree is a new folder, so Claude Code may show
  its "trust this folder" prompt in every new tab. Before the first launch,
  tell the Lead to watch the first tab and accept it. If the Lead's Claude
  Code honors trust on a parent folder, they can accept it once on
  `WTROOT` (open `claude` there once) so the following worktrees inherit it.
- The Lead's local settings (`.claude/settings.local.json`, untracked) are
  copied into every worktree when it is created
  (`references/worktrees.md` section 4), so their allowlists apply there too.

`ORCH_RESULT` tells the plugin's Stop hook (`hooks/close_session.py`) which
result file belongs to this session, so the session **closes by itself**
when the step is done (section 3.1). The trailing `; exit 0` ends the shell
the command runs in, with a clean status, so the tab/window/pane closes with
it.

The Task Agent starts **in its worktree** (`DIR`), so its edits and its
Research Sub-agents' searches stay there. `--add-dir` lets it read the
brief, rules and decisions and write its result under `ROOT/.dev` without
giving it the rest of the Lead's tree. If the step must read ignored files
from `ROOT` (for example `graphify-out/`), add that directory with another
`--add-dir`. Keep the prompt **before** `--add-dir`: the option takes
several paths and would swallow a prompt placed after it. With worktrees
off, `DIR="$ROOT"` and `--add-dir` is not needed.

`--model opus --effort high` runs the Task Agent on the latest Opus at high
effort (the default for current models is `medium`). Its Research
Sub-agents and scouts get their model and effort from their own agent
definitions (`references/models.md`), so nothing else goes on the command
line.

| Terminal | Command |
| --- | --- |
| tmux | `tmux new-window -n "$NAME" -c "$DIR" "$CMD"` |
| Zellij | `zellij action new-tab --name "$NAME" --cwd "$DIR"` then `zellij action write-chars "$CMD"` + Enter (or `zellij run --close-on-exit --name "$NAME" --cwd "$DIR" -- sh -c "$CMD"` for a pane) |
| kitty | `kitty @ launch --type=tab --tab-title "$NAME" --cwd "$DIR" sh -c "$CMD"` (needs `allow_remote_control yes`) |
| WezTerm | `PANE=$(wezterm cli spawn --cwd "$DIR" -- sh -c "$CMD") && wezterm cli set-tab-title --pane-id "$PANE" "$NAME"` |
| iTerm2 | AppleScript snippet below |
| macOS Terminal | AppleScript snippet below |
| WSL (Windows Terminal) | `SEMI='\;'; wt.exe -w 0 new-tab --title "$NAME" wsl.exe -d "$WSL_DISTRO_NAME" --cd "$DIR" -- bash -lc "${CMD//;/$SEMI}"` (`wt.exe` splits its own commands on `;`, so every `;` in `CMD` is passed as `\;`; the `SEMI` variable is needed because bash drops a literal `\;` in the replacement) |
| Windows Terminal (native) | `wt -w 0 new-tab --title "$NAME" -d "$DIR" pwsh -Command "$env:ORCH_RESULT='<RESULT>'; claude '<prompt>' --model opus --effort high --permission-mode <MODE> --settings '<SETTINGS>' --add-dir '<ROOT>/.dev'"` (all paths absolute; no `-NoExit`; the tab does not close by itself, see 3.1) |
| Konsole | `konsole --new-tab --workdir "$DIR" -p tabtitle="$NAME" -e sh -c "$CMD"` |
| GNOME Terminal | `gnome-terminal --tab --title="$NAME" --working-directory="$DIR" -- sh -c "$CMD"` |
| Alacritty | `alacritty msg create-window --working-directory "$DIR" --title "$NAME" -e sh -c "$CMD"` (falls back to `alacritty --title ... -e ...`) |
| VS Code / Cursor, Ghostty, unknown | See fallback below. |

macOS (iTerm2 / Terminal) via AppleScript:

```bash
LINE="cd '$DIR'; printf '\\033]0;%s\\007' '$NAME'; $CMD"

# iTerm2
osascript <<OSA
tell application "iTerm2"
  tell current window
    create tab with default profile
    tell current session to write text "$LINE"
  end tell
end tell
OSA

# macOS Terminal
osascript -e "tell application \"Terminal\" to do script \"$LINE\""
```

Keep `$CMD` free of double quotes (use single quotes, as above) so it can be
interpolated into the AppleScript string safely.

Notes:
- Do not hold the session open after the agent finishes (no `exec $SHELL`,
  no `-NoExit`, no hold option): it closes by itself (section 3.1).
- Quote carefully: the brief path is the only argument the Task Agent
  needs; never inline chat history into the command.
- If a command fails (remote control disabled, binary missing), try the
  fallback instead of switching to a different terminal app.

## 3.1 The session closes when its step is done

Every terminal Task Agent session ends by itself once its step is finished,
so finished steps do not pile up as open tabs:

1. The Task Agent writes its result (`.result.md.tmp`, then `mv`) and ends
   its turn.
2. The plugin's Stop hook (`hooks/close_session.py`) runs. If `ORCH_RESULT`
   is set and that result, written during this session, says `Complete`,
   `Failed` or `Blocked`, it ends the `claude` process two seconds later.
3. `claude` exits, `; exit 0` ends the shell, and the terminal closes the
   tab/window/pane (tmux closes the window, a detached tmux session ends).

A `Blocked` session closes too: the Lead never answers in a Task Agent's
terminal. The Orchestrator asks the question in the main session and
relaunches the step with the answer. It stays open only when there is no
result yet, and when the only result is an older attempt's. Nothing is lost
by closing: the result file holds everything the Orchestrator needs, and
the transcript stays available with `claude --resume` from the step's
worktree (or `ROOT`).

- To keep one session open (debugging a step), add `ORCH_KEEP_OPEN=1`
  before `claude` in its `CMD`.
- iTerm2 and macOS Terminal close the tab only if their profile closes it
  when the shell exits (iTerm2 does by default; macOS Terminal: Settings ->
  Profiles -> Shell -> "When the shell exits: Close if the shell exited
  cleanly").
- WezTerm closes a pane on a clean exit by default, which `; exit 0` gives.
- Native Windows has no `ps`, so the hook does nothing there and the tab
  stays open after the step. The Orchestrator has no way to close it: tell
  the Lead which `orch-s<N>-*` tabs are finished so they close them. WSL
  counts as POSIX: there the hook works and the tab closes.
- The Orchestrator never relies on the tab closing: it still waits for the
  result file (section 5). A tab that closed without a result means the
  session died; handle it like a dead terminal
  (`references/context-scratchpad.md`, resuming).

## 4. Fallback (no scriptable way to open a tab)

VS Code/Cursor integrated terminals and some emulators cannot be driven from
a shell. In that case:

1. If `tmux` is installed, start a detached session and tell the Lead how to
   attach:
   `tmux new-session -d -s "$NAME" -c "$DIR" "$CMD"` ->
   "Run `tmux attach -t $NAME` in a new terminal to watch step N."
2. Otherwise, print the exact command (`cd <DIR> && <CMD>`, which already
   ends in `; exit 0`) and ask the Lead to open a new terminal named
   `$NAME` and paste it; it closes by itself when the step is done. Wait for the
   result file as usual.

Never fall back to running the step inline in the Orchestrator's own session
without the Lead agreeing to switch to single-session mode.

## 5. Waiting for results

### Result files are written atomically

A Task Agent writes its result to
`.dev/tasks/<task-id>/step-[N]-[short-name].result.md.tmp` and then renames it to
`.result.md` (`mv` is atomic on the same filesystem). The Orchestrator
therefore never reads a half-written result: if `.result.md` exists, it is
complete. The same applies when a Task Agent replaces its result after the
Lead answers an escalation.

### Wait in the background, not in the conversation

Do not check the files turn after turn. Start one background command that
exits as soon as **any** running step produces a new result, and let the
harness wake you when it exits (in Claude Code: `Bash` with
`run_in_background: true`, or the `Monitor` tool):

```bash
# One path per running or held step; exits with the first result not merged yet,
# or after 30 minutes with no result, so a dead step never leaves this running.
deadline=$(( $(date +%s) + 1800 ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  for f in "$TASK_DIR"/step-2-routes.result.md "$TASK_DIR"/step-4-docs.result.md; do
    [ -f "$f" ] && { [ ! -f "$f.merged" ] || [ "$f" -nt "$f.merged" ]; } \
      && { echo "$f"; exit 0; }
  done
  sleep 5
done
echo "TIMEOUT"; exit 1
```

On `TIMEOUT`, check each running step's terminal (`orch-sN-name`) or
inline agent: a step still working gets a new wait; a step whose session
ended without a result is treated as died mid-way
(`references/context-scratchpad.md`, resume) and reported to the Lead.
Never leave a wait running when you stop orchestrating.

After merging a result, `touch <result>.merged`. A result counts as new
while it has no `.merged` marker or is newer than it, so nothing that lands
between two waits is missed, and a result replaced after an escalation is
picked up again.

While an `AskUserQuestion` is open, the Orchestrator's turn is blocked:
results that land meanwhile wait (Task Agents keep working in their tabs)
and are integrated right after the Lead answers. Do not expect integration
progress during an escalation.

When it exits: merge that result into the scratchpad, touch its marker, apply the launch rule
(`references/parallelization.md` section 3), and start a new wait over the
steps still running. Blocked and failed steps follow
`references/parallelization.md` section 5: only their dependents are held.

## 6. Inline runner for small steps

Opening a terminal and starting a full CLI session has a fixed cost that
dominates a small step. A step the dependency map marks **inline**
(`references/parallelization.md` section 1) skips the terminal:

- The Orchestrator creates the step's worktree like for any other step
  (`references/worktrees.md` section 4), writes the same brief file and
  starts the Task Agent with the inline `Agent` tool (a general-purpose
  type that can edit), `model: "sonnet"` (small steps do not need Opus;
  `references/models.md`), `run_in_background: true`, no
  `isolation` parameter (the Orchestrator's own worktree replaces it), and
  a prompt of "Read <absolute brief path> and execute it exactly as
  written. Your working directory is NOT your worktree: use absolute paths
  under <worktree path> for every Read, Edit and Write, and start every
  Bash command with `cd <worktree path> &&`. Reply only with
  `done: <result path>`." The brief, for inline steps, gives every path
  (owned files included) as an absolute path under the worktree.
- **Did it edit the Lead's tree?** The inline agent runs in the
  background while the Orchestrator keeps integrating and committing
  other steps' patches, and the Lead may edit files too, so a plain
  before/after `git status` raises false alarms. Instead:

  ```bash
  BEFORE="$(snapshot)"                     # references/worktrees.md section 3, right before launching
  # ... while it runs: append every integrated patch's --name-status paths to INTEGRATED
  AFTER="$(snapshot)"                      # when it replies
  git -C "$ROOT" diff --name-only "$BEFORE" "$AFTER"   # .dev/ is already left out
  ```

  Drop every path in `INTEGRATED` (those changes are the Orchestrator's
  own). Of what is left:
  - a path the inline step **owns** -> contract violation: it edited the
    Lead's copy instead of its worktree. Do not integrate or commit the
    step; report the paths to the Lead.
  - any other path -> unexplained, most likely the Lead's own edit. Ask
    the Lead once ("did you change <paths>?"); only if they did not is it
    a violation. Never flag it silently and never revert it.

  Its worktree patch then goes through the same ownership and apply
  checks as any other step (`references/worktrees.md` section 5). Its reply lands in the Orchestrator's own
  context, so it must stay one line; everything else goes in the result
  file, which the Orchestrator reads like any other.
- It is still a Level 1 Task Agent with the same brief, owned files, rules
  and result file. The only differences: no terminal name, and it cannot
  spawn Research Sub-agents (inline agents cannot nest), so it relies on
  `.dev/tasks/<task-id>/research/` and its own targeted reads.
- Like a terminal Task Agent, it never talks to the Lead. On anything that
  needs the Lead, it writes a `Blocked` result with the `escalate_to_lead` payload and stops;
  the Orchestrator escalates in the main session, logs the answer in
  `.dev/tasks/<task-id>/_decisions.md`, and relaunches the step (inline or in a
  terminal) with a `## Previous attempt` section holding the answer.
- Record it in the scratchpad as `Runner: inline`.

If an inline step turns out bigger than expected (it needs research or
several escalations), relaunch it in a terminal instead.
