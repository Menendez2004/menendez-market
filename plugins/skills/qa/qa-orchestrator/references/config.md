# .qa/config.yml Template

Copy this to `.qa/config.yml` in your project root. This file SHOULD be committed.

```yaml
issue_tracker:
  provider: auto        # auto | linear | github | jira | none
  detected: none        # filled by installer or manually

  linear:
    team_id: ""
    label_names: ["Bug", "QA"]

  github:
    repo: ""            # owner/repo format
    labels: ["bug", "qa"]

  jira:
    project_key: ""
    issue_type: "Bug"

  # Where security findings (auth, injection, webhook, data exposure) go.
  # report-only (default) | github-advisory | private-tracker
  security: report-only
  security_private: false   # set true only if the tracker project/team is restricted

qa_api_adversary:
  # Hosts the adversary may attack. Never list production.
  allowed_hosts:
    - localhost
    - 127.0.0.1
  limits:
    requests_per_second: 5
    requests_per_endpoint: 200
    concurrency: 10
    max_body_bytes: 1048576

playwright:
  available: false

personalities:
  builtin:
    - qa-happy-path
    - qa-api-adversary
    - qa-debugger
  custom: []

severity_map:
  BLOCKER: 1
  HIGH: 2
  MEDIUM: 3
  LOW: 4
```
