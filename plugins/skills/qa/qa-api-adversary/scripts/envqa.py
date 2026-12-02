#!/usr/bin/env python3
"""Read .env.qa safely: parse without executing, never print secret values.

As a module: `parse_env(path)` and `secret_items(env)` are used by the other
scripts in this folder.

As a command, it only reports which keys are set:
  python3 envqa.py check QA_API_URL QA_AUTH_TOKEN [--env-file .env.qa]
prints `set` or `missing` per key and exits 1 if any is missing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

# Keys whose values are configuration, not secrets. Everything else in
# .env.qa is treated as secret (default deny).
NON_SECRET_KEYS = re.compile(
    r"^QA_(\w+_URL|API_BASE_PATH|AUTH_METHOD|API_KEY_HEADER|AGENT_TIMEOUT|AUTO_CREATE_ISSUES|GITHUB_REPO|LINEAR_TEAM_ID)$"
)
TRIVIAL_VALUE = re.compile(r"^(true|false|yes|no|none|null|bearer|cookie|api-key|\d{1,5})$", re.IGNORECASE)


def parse_env(path: Path) -> Dict[str, str]:
    """Parse KEY=value lines. Comments, blanks and malformed lines are skipped."""
    env: Dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        name, sep, value = line.partition("=")
        name = name.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            continue
        value = value.strip()
        if value[:1] in ("'", '"') and value.find(value[0], 1) > 0:
            value = value[1:value.find(value[0], 1)]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].rstrip()
        env[name] = value
    return env


def secret_items(env: Dict[str, str]) -> List[Tuple[str, str]]:
    """(key, value) pairs to redact, longest value first."""
    items = [
        (k, v)
        for k, v in env.items()
        if v and len(v) >= 4 and not NON_SECRET_KEYS.match(k) and not TRIVIAL_VALUE.match(v)
    ]
    return sorted(items, key=lambda kv: len(kv[1]), reverse=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Report which .env.qa keys are set (never their values)")
    parser.add_argument("command", choices=["check"])
    parser.add_argument("keys", nargs="+")
    parser.add_argument("--env-file", default=Path(".env.qa"), type=Path)
    args = parser.parse_args()
    try:
        env = parse_env(args.env_file)
    except OSError as exc:
        print(f"cannot read {args.env_file}: {exc.strerror}", file=sys.stderr)
        return 2
    missing = 0
    for key in args.keys:
        state = "set" if env.get(key) else "missing"
        missing += state == "missing"
        print(f"{key}: {state}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
