#!/usr/bin/env python3
"""Sign a webhook body with a secret read from .env.qa, without exposing it.

The secret is read by key name from the env file inside this process, so it
never appears in a command line, the process list, shell history or the
transcript. Only the timestamp and signature are printed.

Usage:
  python3 sign_webhook.py --key QA_WEBHOOK_SECRET --body-file body.json \
      --template '{timestamp}.{body}' [--prefix 'sha256='] \
      [--timestamp 1700000000 | --age 400] [--algo sha256] \
      [--encoding hex|base64] [--env-file .env.qa]

Output (one line): <timestamp> <signature>

The template, prefix, algorithm and encoding come from the test plan's
`Signing` field for that webhook. Placeholders: {timestamp}, {body}.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import sys
import time
from pathlib import Path


def read_key(env_file: Path, key: str) -> str:
    """Return the value of `key` from a dotenv file, without executing it."""
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        sys.exit(f"cannot read {env_file}: {exc.strerror}")
    for line in lines:
        line = line.strip()
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        name, sep, value = line.partition("=")
        if sep and name.strip() == key:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            if not value:
                sys.exit(f"{key} is empty in {env_file}")
            return value
    sys.exit(f"{key} not found in {env_file}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--key", required=True, help=".env.qa key holding the signing secret")
    parser.add_argument("--body-file", required=True, type=Path, help="file with the exact raw body")
    parser.add_argument("--template", default="{timestamp}.{body}", help="signed string, e.g. '{timestamp}.{body}'")
    parser.add_argument("--prefix", default="", help="prefix for the signature header value, e.g. 'sha256='")
    parser.add_argument("--algo", default="sha256", choices=["sha1", "sha256", "sha512"])
    parser.add_argument("--encoding", default="hex", choices=["hex", "base64"])
    parser.add_argument("--env-file", default=Path(".env.qa"), type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--timestamp", type=int, help="explicit unix timestamp")
    group.add_argument("--age", type=int, default=0, help="seconds in the past (replay/expiry tests)")
    args = parser.parse_args()

    secret = read_key(args.env_file, args.key)
    try:
        body = args.body_file.read_bytes()
    except OSError as exc:
        sys.exit(f"cannot read {args.body_file}: {exc.strerror}")

    ts = args.timestamp if args.timestamp is not None else int(time.time()) - args.age
    head, sep, tail = args.template.partition("{body}")
    if not sep:
        sys.exit("--template must contain {body}")
    message = (
        head.replace("{timestamp}", str(ts)).encode()
        + body
        + tail.replace("{timestamp}", str(ts)).encode()
    )

    digest = hmac.new(secret.encode(), message, getattr(hashlib, args.algo)).digest()
    sig = digest.hex() if args.encoding == "hex" else base64.b64encode(digest).decode()
    print(f"{ts} {args.prefix}{sig}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
