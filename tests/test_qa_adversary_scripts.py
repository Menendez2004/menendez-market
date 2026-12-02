"""Tests for the qa-api-adversary scripts: env parsing, preflight, redaction, signing."""

from __future__ import annotations

import hashlib
import hmac
import importlib.util
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "plugins" / "skills" / "qa" / "qa-api-adversary" / "scripts"
sys.path.insert(0, str(SCRIPTS))


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


envqa = load("envqa")
preflight = load("preflight")
redact_mod = load("redact")

ENV = textwrap.dedent(
    """\
    # comment
    QA_API_URL="https://staging-api.example.com:8443/api"
    export QA_AUTH_TOKEN='tok_live_abcdef123456'
    QA_ADMIN_PASSWORD=S3cret!pass  # inline comment
    QA_TEST_USER_EMAIL=qa-user@acme.test
    QA_AUTH_METHOD=bearer
    QA_AGENT_TIMEOUT=300
    QA_WEBHOOK_SECRET=whsec_xyz789
    QA_EMPTY=
    not a line
    """
)

CONFIG = textwrap.dedent(
    """\
    issue_tracker:
      provider: none
    qa_api_adversary:
      # never production
      allowed_hosts:
        - localhost
        - "staging-api.example.com"
      limits:
        requests_per_second: 2
    personalities:
      builtin:
        - qa-happy-path
    """
)


def run(script: str, *args: str, cwd: Path, stdin: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        cwd=cwd, input=stdin, capture_output=True, text=True, check=False,
    )


class ProjectDir(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        (self.dir / ".env.qa").write_text(ENV, encoding="utf-8")
        (self.dir / ".qa").mkdir()
        (self.dir / ".qa" / "config.yml").write_text(CONFIG, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def git_init(self, ignore: str) -> None:
        subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True)
        (self.dir / ".gitignore").write_text(ignore, encoding="utf-8")


class EnvQaTests(ProjectDir):
    def test_parse(self) -> None:
        env = envqa.parse_env(self.dir / ".env.qa")
        self.assertEqual(env["QA_API_URL"], "https://staging-api.example.com:8443/api")
        self.assertEqual(env["QA_AUTH_TOKEN"], "tok_live_abcdef123456")
        self.assertEqual(env["QA_ADMIN_PASSWORD"], "S3cret!pass")
        self.assertEqual(env["QA_EMPTY"], "")
        self.assertNotIn("not a line", " ".join(env))

    def test_secret_items_default_deny(self) -> None:
        keys = {k for k, _ in envqa.secret_items(envqa.parse_env(self.dir / ".env.qa"))}
        self.assertEqual(keys, {"QA_AUTH_TOKEN", "QA_ADMIN_PASSWORD", "QA_TEST_USER_EMAIL", "QA_WEBHOOK_SECRET"})

    def test_shell_loader_matches_parser(self) -> None:
        """The envqa() shell function documented in SKILL.md agrees with parse_env."""
        skill = (SCRIPTS.parent / "SKILL.md").read_text(encoding="utf-8")
        func = next(line for line in skill.splitlines() if line.startswith("envqa() {"))
        (self.dir / ".env.qa").write_text(
            ENV + "QA_QUOTED_COMMENT=\"a b#c\"  # note\nQA_TRAILING=val   \n", encoding="utf-8"
        )
        env = envqa.parse_env(self.dir / ".env.qa")
        for key in ("QA_API_URL", "QA_AUTH_TOKEN", "QA_ADMIN_PASSWORD", "QA_QUOTED_COMMENT", "QA_TRAILING"):
            res = subprocess.run(
                ["bash", "-c", f'{func}\nprintf "%s" "$(envqa {key})"'],
                cwd=self.dir, capture_output=True, text=True, check=True,
            )
            self.assertEqual(res.stdout, env[key], key)
        self.assertEqual(env["QA_QUOTED_COMMENT"], "a b#c")

    def test_check_never_prints_values(self) -> None:
        res = run("envqa.py", "check", "QA_AUTH_TOKEN", "QA_EMPTY", cwd=self.dir)
        self.assertEqual(res.returncode, 1)
        self.assertIn("QA_AUTH_TOKEN: set", res.stdout)
        self.assertIn("QA_EMPTY: missing", res.stdout)
        self.assertNotIn("tok_live", res.stdout + res.stderr)


class PreflightTests(ProjectDir):
    def test_config_parser(self) -> None:
        cfg = preflight.read_adversary_config(CONFIG)
        self.assertEqual(cfg["allowed_hosts"], ["localhost", "staging-api.example.com"])
        self.assertEqual(cfg["limits"], {"requests_per_second": 2})
        inline = preflight.read_adversary_config("qa_api_adversary:\n  allowed_hosts: [a.test, 'b.test']\n")
        self.assertEqual(inline["allowed_hosts"], ["a.test", "b.test"])

    def test_passes(self) -> None:
        self.git_init(".env.qa\n.dev/\n")
        res = run("preflight.py", "--require", "QA_AUTH_TOKEN", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("requests_per_second=2", res.stdout)
        self.assertNotIn("tok_live", res.stdout)

    def test_host_not_allowed(self) -> None:
        self.git_init(".env.qa\n.dev/\n")
        env = ENV.replace("staging-api.example.com", "api.example.com")
        (self.dir / ".env.qa").write_text(env, encoding="utf-8")
        res = run("preflight.py", cwd=self.dir)
        self.assertEqual(res.returncode, 1)
        self.assertIn("api.example.com is NOT in allowed_hosts", res.stdout)

    def test_lookalike_host_not_allowed(self) -> None:
        self.git_init(".env.qa\n.dev/\n")
        env = ENV.replace("staging-api.example.com", "stagingXapi.example.com")
        (self.dir / ".env.qa").write_text(env, encoding="utf-8")
        self.assertEqual(run("preflight.py", cwd=self.dir).returncode, 1)

    def test_not_ignored_and_missing_key(self) -> None:
        self.git_init("")
        res = run("preflight.py", "--require", "QA_EMPTY", cwd=self.dir)
        self.assertEqual(res.returncode, 1)
        self.assertIn(".env.qa is NOT git-ignored", res.stdout)
        self.assertIn("QA_EMPTY is missing", res.stdout)


class RedactTests(ProjectDir):
    def redact(self, text: str) -> str:
        secrets = envqa.secret_items(envqa.parse_env(self.dir / ".env.qa"))
        return redact_mod.redact(text, secrets)

    def test_env_values(self) -> None:
        out = self.redact('{"password": "S3cret!pass"} pw=S3cret%21pass url=https://staging-api.example.com:8443/api')
        self.assertNotIn("S3cret", out)
        self.assertIn("<redacted:QA_ADMIN_PASSWORD>", out)
        self.assertIn("https://staging-api.example.com", out)

    def test_headers_keep_scheme_and_key_name(self) -> None:
        out = self.redact(
            "Authorization: Bearer tok_live_abcdef123456\n"
            "X-Other-Token: abc123def\n"
            "Set-Cookie: sid=abc123; Path=/; HttpOnly\n"
            "X-Signature: sha256=deadbeef\n"
            "Content-Type: application/json\n"
        )
        self.assertIn("Authorization: Bearer <redacted:QA_AUTH_TOKEN>", out)
        self.assertIn("X-Other-Token: <redacted:token>", out)
        self.assertIn("Set-Cookie: sid=<redacted:cookie>; Path=/; HttpOnly", out)
        self.assertIn("X-Signature: <redacted:secret>", out)
        self.assertIn("Content-Type: application/json", out)

    def test_patterns(self) -> None:
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiI0MiJ9.c2lnbmF0dXJl"
        out = self.redact(
            f'{{"access_token": "{jwt}", "refresh_token": "r-123", "name": "ok"}}\n'
            "postgres://app:hunter2@db.internal:5432/app\n"
            "contact maria.lopez@cliente.com\n"
            "/cb?code=1&token=abc123&x=2\n"
            "-----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY-----\n"
        )
        for leaked in (jwt, "r-123", "hunter2", "maria.lopez", "abc123", "MIIE"):
            self.assertNotIn(leaked, out)
        self.assertIn('"name": "ok"', out)
        self.assertIn("postgres://<redacted:user>:<redacted:password>@db.internal", out)

    def test_idempotent(self) -> None:
        once = self.redact("Authorization: Bearer tok_live_abcdef123456")
        self.assertEqual(self.redact(once), once)

    def test_truncate(self) -> None:
        out = redact_mod.truncate("ñ" * 2000, 2048)
        self.assertLessEqual(len(out.split("…")[0].encode("utf-8")), 2048)
        self.assertIn("[truncated", out)
        self.assertEqual(redact_mod.truncate("short", 2048), "short")

    def test_cli_in_place(self) -> None:
        f = self.dir / "run.md"
        f.write_text("token tok_live_abcdef123456\n", encoding="utf-8")
        res = run("redact.py", "--in-place", "run.md", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(f.read_text(encoding="utf-8"), "token <redacted:QA_AUTH_TOKEN>\n")


class SignWebhookTests(ProjectDir):
    def test_signature_matches_manual_hmac(self) -> None:
        (self.dir / "body.json").write_bytes(b'{"a":1}\n')
        res = run(
            "sign_webhook.py", "--key", "QA_WEBHOOK_SECRET", "--body-file", "body.json",
            "--timestamp", "100", "--prefix", "sha256=", cwd=self.dir,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        expected = hmac.new(b"whsec_xyz789", b'100.{"a":1}\n', hashlib.sha256).hexdigest()
        self.assertEqual(res.stdout.strip(), f"100 sha256={expected}")
        self.assertNotIn("whsec", res.stdout + res.stderr)

    def test_missing_key(self) -> None:
        (self.dir / "body.json").write_bytes(b"{}")
        res = run("sign_webhook.py", "--key", "NOPE", "--body-file", "body.json", cwd=self.dir)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("NOPE not found", res.stderr)


if __name__ == "__main__":
    unittest.main()
