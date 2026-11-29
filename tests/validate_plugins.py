#!/usr/bin/env python3
"""Validate the marketplace manifest and every plugin it lists.

Checks, for every plugin in .claude-plugin/marketplace.json:
- the source folder exists, the name is unique, the version is x.y.z;
- every `skills` path holds a SKILL.md whose front matter parses, has a
  `description`, and whose `name` matches its folder;
- a SKILL.md `metadata.version` written as x.y.z equals the marketplace version;
- every `agents` file exists and has `name` and `description`;
- every hook command's ${CLAUDE_PLUGIN_ROOT}/... path exists;
- a mod's .claude-plugin/plugin.json parses and matches name and version;
- files a SKILL.md names in backticks (references/..., rules/..., ...) exist.
Also fails on a SKILL.md under plugins/ that no plugin lists.

Exits 1 with one line per problem. Needs PyYAML.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
HOOK_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"'\s]+)")
# `references/foo.md`, `rules/bar.md`, ... named in a SKILL.md.
LOCAL_REF = re.compile(r"`((?:references|rules|agents|hooks|scripts|assets)/[A-Za-z0-9_./-]+)`")

errors: list[str] = []


def error(where: Path | str, message: str) -> None:
    where = where.relative_to(REPO) if isinstance(where, Path) else where
    errors.append(f"{where}: {message}")


def front_matter(path: Path) -> dict | None:
    match = FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        error(path, "no YAML front matter (--- ... ---) at the top")
        return None
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as exc:
        error(path, f"front matter is not valid YAML: {exc}")
        return None
    if not isinstance(data, dict):
        error(path, "front matter is not a mapping")
        return None
    return data


def check_skill(skill_dir: Path, plugin: dict) -> None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        error(skill_dir, "listed in `skills` but has no SKILL.md")
        return
    meta = front_matter(skill_md)
    if meta is None:
        return
    if meta.get("name") != skill_dir.name:
        error(skill_md, f"name {meta.get('name')!r} does not match its folder {skill_dir.name!r}")
    if not str(meta.get("description") or "").strip():
        error(skill_md, "missing description")
    version = str((meta.get("metadata") or {}).get("version", ""))
    if SEMVER.match(version) and version != plugin.get("version"):
        error(skill_md, f"metadata.version {version} != marketplace version {plugin.get('version')}")
    text = skill_md.read_text(encoding="utf-8")
    for ref in sorted(set(LOCAL_REF.findall(text))):
        if not (skill_dir / ref).exists():
            error(skill_md, f"names `{ref}`, which does not exist")


def check_plugin(plugin: dict, seen: set[str], listed: set[Path]) -> None:
    name = plugin.get("name") or "<no name>"
    where = f"marketplace.json [{name}]"
    if name in seen:
        error(where, "duplicate plugin name")
    seen.add(name)
    if not SEMVER.match(str(plugin.get("version", ""))):
        error(where, f"version {plugin.get('version')!r} is not x.y.z")
    if not str(plugin.get("description") or "").strip():
        error(where, "missing description")
    source = (REPO / str(plugin.get("source", ""))).resolve()
    if not source.is_dir() or REPO not in source.parents:
        error(where, f"source {plugin.get('source')!r} is not a folder in this repo")
        return

    for rel in plugin.get("skills") or []:
        skill_dir = (source / rel).resolve()
        listed.add(skill_dir / "SKILL.md")
        check_skill(skill_dir, plugin)

    for rel in plugin.get("agents") or []:
        agent = source / rel
        if not agent.is_file():
            error(where, f"agent {rel} does not exist")
            continue
        meta = front_matter(agent)
        if meta is not None:
            for key in ("name", "description"):
                if not str(meta.get(key) or "").strip():
                    error(agent, f"missing {key}")

    hooks = json.dumps(plugin.get("hooks") or {})
    for rel in HOOK_PATH.findall(hooks.replace('\\"', '"')):
        if not (source / rel).is_file():
            error(where, f"hook command points at {rel}, which does not exist")

    manifest = source / ".claude-plugin" / "plugin.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            error(manifest, f"invalid JSON: {exc}")
            return
        for key in ("name", "version"):
            if data.get(key) != plugin.get(key):
                error(manifest, f"{key} {data.get(key)!r} != marketplace {key} {plugin.get(key)!r}")
    for hooks_json in source.glob("hooks/*.json"):
        try:
            json.loads(hooks_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            error(hooks_json, f"invalid JSON: {exc}")


def main() -> int:
    marketplace = REPO / ".claude-plugin" / "marketplace.json"
    try:
        data = json.loads(marketplace.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"{marketplace.relative_to(REPO)}: {exc}")
        return 1
    for key in ("name", "owner", "plugins"):
        if key not in data:
            error(marketplace, f"missing {key}")

    seen: set[str] = set()
    listed: set[Path] = set()
    for plugin in data.get("plugins") or []:
        check_plugin(plugin, seen, listed)

    for skill_md in sorted((REPO / "plugins").rglob("SKILL.md")):
        if skill_md.resolve() not in listed:
            error(skill_md, "not listed by any plugin in marketplace.json")

    for line in errors:
        print(line)
    print(f"{len(data.get('plugins') or [])} plugins checked, {len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
