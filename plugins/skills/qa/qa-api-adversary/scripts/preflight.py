#!/usr/bin/env python3
"""Preflight for qa-api-adversary. Prints no secret values.

Checks, from the project root:
  1. QA_API_URL is set and its host is in .qa/config.yml →
     qa_api_adversary.allowed_hosts
  2. .env.qa and .dev/qa/ are ignored by git
  3. every --require key is set in .env.qa
Then prints the request limits to respect.

Usage:
  python3 preflight.py [--require QA_AUTH_TOKEN QA_TEST_USER_2_EMAIL ...]
                       [--env-file .env.qa] [--config .qa/config.yml]

Exit 0 when every check passes, 1 otherwise. Never start testing on exit 1.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from envqa import parse_env  # noqa: E402

DEFAULT_LIMITS = {
    "requests_per_second": 5,
    "requests_per_endpoint": 200,
    "concurrency": 10,
    "max_body_bytes": 1048576,
}


def _clean(value: str) -> str:
    value = value.split(" #", 1)[0].strip()
    return value.strip("'\"").strip()


def read_adversary_config(text: str) -> Dict[str, object]:
    """Minimal parser for the `qa_api_adversary:` block (no PyYAML needed).

    Supports `allowed_hosts` as a block list or an inline `[a, b]` list,
    and `limits` as a block of `key: number` lines.
    """
    hosts: List[str] = []
    limits: Dict[str, int] = {}
    in_block = False
    sub: Optional[str] = None
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0:
            in_block = line.split(":", 1)[0] == "qa_api_adversary"
            sub = None
            continue
        if not in_block:
            continue
        key, sep, rest = line.partition(":")
        if line.startswith("- "):
            if sub == "allowed_hosts":
                hosts.append(_clean(line[2:]))
            continue
        if not sep:
            continue
        key, rest = key.strip(), rest.strip()
        if key == "allowed_hosts":
            sub = key
            if rest.startswith("["):
                hosts.extend(_clean(h) for h in rest.strip("[]").split(",") if _clean(h))
            continue
        if key == "limits":
            sub = key
            continue
        if sub == "limits" and re.fullmatch(r"\d+", _clean(rest)):
            limits[key] = int(_clean(rest))
        elif indent <= 2:
            sub = None
    return {"allowed_hosts": [h.lower() for h in hosts if h], "limits": limits}


def git_ignored(path: str) -> Optional[bool]:
    """True/False if inside a git work tree, None if git can't tell."""
    try:
        inside = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True, check=False
        )
        if inside.returncode != 0:
            return None
        result = subprocess.run(["git", "check-ignore", "-q", path], capture_output=True, check=False)
    except OSError:
        return None
    return result.returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description="qa-api-adversary preflight")
    parser.add_argument("--require", nargs="*", default=[], help=".env.qa keys that must be set")
    parser.add_argument("--env-file", default=Path(".env.qa"), type=Path)
    parser.add_argument("--config", default=Path(".qa/config.yml"), type=Path)
    args = parser.parse_args()

    failures = 0

    def report(ok: bool, message: str) -> None:
        nonlocal failures
        failures += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {message}")

    try:
        env = parse_env(args.env_file)
    except OSError:
        report(False, f"{args.env_file} not readable — create it from the qa-orchestrator template")
        env = {}

    try:
        config = read_adversary_config(args.config.read_text(encoding="utf-8"))
    except OSError:
        report(False, f"{args.config} not readable")
        config = {"allowed_hosts": [], "limits": {}}

    api_url = env.get("QA_API_URL", "")
    host = (urlsplit(api_url).hostname or "").lower() if "://" in api_url else ""
    allowed = config["allowed_hosts"]
    if not host:
        report(False, "QA_API_URL is missing or has no scheme (e.g. https://staging-api.example.com)")
    elif not allowed:
        report(False, "qa_api_adversary.allowed_hosts is empty or missing in .qa/config.yml")
    else:
        report(host in allowed, f"target host {host} {'is' if host in allowed else 'is NOT'} in allowed_hosts")

    for path in (str(args.env_file), ".dev/qa/"):
        ignored = git_ignored(path)
        if ignored is None:
            print(f"WARN not a git work tree — cannot confirm {path} is ignored")
        else:
            report(ignored, f"{path} {'is' if ignored else 'is NOT'} git-ignored")

    for key in args.require:
        report(bool(env.get(key)), f"{key} {'is set' if env.get(key) else 'is missing'}")

    limits = dict(DEFAULT_LIMITS)
    limits.update(config["limits"])
    print("LIMITS " + " ".join(f"{k}={v}" for k, v in limits.items()))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
