# qa-orchestrator: examples and troubleshooting

Moved out of SKILL.md so the skill body stays small in context.

## Examples

- **Full run (interactive):** "Run QA on PR #42" → fetches PR, extracts ticket context, selects agents, waits for confirmation, spawns in parallel, collects results, offers triage.
- **Full run (CI):** `--non-interactive --pr 42` → fetches PR author, extracts ticket, auto-selects agents, runs, files HIGH+ bugs as GitHub issues assigned to PR author, writes report.
- **View reports:** "Show me the last QA report" → Mode B lists and displays the most recent report.
- **Re-test:** "Re-run the failing tests from yesterday's QA" → Mode C extracts failures from the report and re-runs only those.

### Positive Trigger

User: "Run QA agents against the test plan and generate a report"

### Non-Trigger

User: "Write a unit test for the login function"

## Troubleshooting

- Error: No .qa/config.yml found
- Cause: QA agents have not been installed in this project
- Solution: Run the install script from the qa-orchestrator assets, or manually create `.qa/config.yml` from the template in `references/config.md`
- Expected behavior: Configuration file exists with issue tracker and personality settings

- Error: Test plan is empty
- Cause: User has not defined test scenarios in `.qa/test-plan.md`
- Solution: Fill in the test plan using the template in `references/test-plan.md`
- Expected behavior: Agent reads flows and endpoints from the test plan

- Error: No agents selected
- Cause: Test plan has neither UI flows nor API endpoints, and no custom personalities configured
- Solution: Add content to the test plan or register custom personalities in `.qa/config.yml`
- Expected behavior: At least one agent is selected for the QA run

- Error: Parallel agent spawning fails
- Cause: Tool permissions may not allow multiple concurrent Agent calls
- Solution: Fall back to sequential agent execution (Option 3 in spawn hierarchy)
- Expected behavior: Agents run one at a time and results are collected after each completes

- Error: Bug fixer cannot determine project tech stack
- Cause: No CLAUDE.md or README.md in the project
- Solution: Add project documentation or tell the bug fixer what tech stack to expect
- Expected behavior: Bug fixer adapts its approach to the project's conventions

- Error: GitHub issue creation fails in CI
- Cause: `mcp__github__create_issue` not available or GITHUB_TOKEN not set
- Solution: Ensure GitHub MCP is configured in the CI environment
- Expected behavior: HIGH+ bugs filed as GitHub issues assigned to PR author