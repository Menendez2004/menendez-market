#!/usr/bin/env python3
"""Redact credentials and personal data from QA output before it is kept.

Replaces:
  - every secret value from .env.qa (raw, URL-encoded and JSON-escaped) with
    <redacted:KEY>; URLs and plain settings are kept (see envqa.NON_SECRET_KEYS)
  - credential headers (Authorization, Cookie, Set-Cookie, *-Token, *-Key,
    *-Signature), keeping an Authorization scheme word such as "Bearer"
  - JWTs, token/password-like JSON fields, user:password@ in URLs,
    private key blocks, and email addresses

Usage:
  python3 redact.py [FILE ...] [--in-place] [--truncate BYTES] [--env-file .env.qa]
Reads stdin when no FILE is given and writes to stdout unless --in-place.
--truncate cuts each input to BYTES after redaction (use 2048 for response bodies).

Pattern redaction catches the common cases, not all of them: still read
what you keep, especially names, phone numbers and addresses in bodies.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Tuple
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from envqa import parse_env, secret_items  # noqa: E402

MARK = "<redacted:"

HEADER = re.compile(
    r"(?im)^(?P<name>[ \t]*(?:[\w-]*-)?(?:authorization|proxy-authorization|cookie|set-cookie|"
    r"x-api-key|api-key|apikey|[\w-]*-token|[\w-]*-key|[\w-]*-signature|signature|x-csrf-token))"
    r"(?P<sep>[ \t]*:[ \t]*)(?P<value>[^\r\n]*)"
)
AUTH_SCHEME = re.compile(r"^(Bearer|Basic|Token|Digest|ApiKey|Api-Key|Bot|SSWS)\s+", re.IGNORECASE)
JWT = re.compile(r"\beyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
JSON_FIELD = re.compile(
    r'(?i)("(?:[\w-]*_)?(?:access_token|refresh_token|id_token|token|password|passwd|secret|client_secret|'
    r'api_?key|session(?:_?id)?|authorization|cookie|signature|otp|pin|ssn|card_number|cvv)"\s*:\s*)'
    r'("(?:[^"\\]|\\.)*"|-?\d+)'
)
FORM_FIELD = re.compile(
    r"(?i)(?<![\w-])((?:access_token|refresh_token|id_token|token|password|passwd|secret|client_secret|"
    r"api_?key|session_?id|signature|sig)=)([^&\s\"'<>]+)"
)
URL_CREDS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)([^/\s:@]+):([^@\s/]+)@")
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.DOTALL)
EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")


def _env_variants(secrets: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    variants = []
    for key, value in secrets:
        for form in {value, quote(value, safe=""), json.dumps(value)[1:-1]}:
            variants.append((form, f"{MARK}{key}>"))
    return sorted(variants, key=lambda fv: len(fv[0]), reverse=True)


def _header(match: "re.Match[str]") -> str:
    name, sep, value = match.group("name"), match.group("sep"), match.group("value")
    if not value.strip() or (MARK in value and not JWT.search(value)):
        return match.group(0)
    lname = name.strip().lower()
    if lname in ("set-cookie", "cookie"):
        parts = []
        for part in value.split(";"):
            k, eq, v = part.partition("=")
            is_attr = k.strip().lower() in ("path", "domain", "expires", "max-age", "samesite", "secure", "httponly")
            parts.append(part if (not eq or is_attr or MARK in v) else f"{k}=<redacted:cookie>")
        return f"{name}{sep}{';'.join(parts)}"
    scheme = AUTH_SCHEME.match(value)
    prefix = scheme.group(0) if scheme else ""
    return f"{name}{sep}{prefix}<redacted:{'token' if 'auth' in lname or 'token' in lname else 'secret'}>"


def redact(text: str, secrets: List[Tuple[str, str]]) -> str:
    for form, replacement in _env_variants(secrets):
        if len(form) >= 4:
            text = text.replace(form, replacement)
    text = PRIVATE_KEY.sub("<redacted:private-key>", text)
    text = URL_CREDS.sub(r"\1<redacted:user>:<redacted:password>@", text)
    text = HEADER.sub(_header, text)
    text = JWT.sub("<redacted:jwt>", text)
    text = JSON_FIELD.sub(lambda m: m.group(0) if MARK in m.group(2) else f'{m.group(1)}"<redacted:secret>"', text)
    text = FORM_FIELD.sub(lambda m: m.group(0) if MARK in m.group(2) else f"{m.group(1)}<redacted:secret>", text)
    text = EMAIL.sub("<redacted:email>", text)
    return text


def truncate(text: str, limit: int) -> str:
    data = text.encode("utf-8")
    if limit <= 0 or len(data) <= limit:
        return text
    kept = data[:limit].decode("utf-8", errors="ignore")
    return f"{kept}…[truncated {len(data) - len(kept.encode('utf-8'))} bytes]"


def main() -> int:
    parser = argparse.ArgumentParser(description="Redact credentials and personal data")
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--in-place", action="store_true")
    parser.add_argument("--truncate", type=int, default=0, metavar="BYTES")
    parser.add_argument("--env-file", default=Path(".env.qa"), type=Path)
    args = parser.parse_args()

    try:
        secrets = secret_items(parse_env(args.env_file))
    except OSError:
        print(f"warning: {args.env_file} not readable; redacting by pattern only", file=sys.stderr)
        secrets = []

    if not args.files:
        if args.in_place:
            parser.error("--in-place needs FILE arguments")
        sys.stdout.write(truncate(redact(sys.stdin.read(), secrets), args.truncate))
        return 0
    for path in args.files:
        text = path.read_text(encoding="utf-8", errors="replace")
        out = truncate(redact(text, secrets), args.truncate)
        if args.in_place:
            path.write_text(out, encoding="utf-8")
        else:
            sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
