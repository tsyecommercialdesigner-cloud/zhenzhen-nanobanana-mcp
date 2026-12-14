"""Exercise the actual PowerShell upgrade with real local Git and offline substitutes."""

import os
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAG = (
    "v" + tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
)
SCRIPT = ROOT / "scripts" / "upgrade-from-github.ps1"
ORIGIN = "https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp.git"


class UpgradeTests(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", self.repo, *args], encoding="utf-8", env=self.env
        ).strip()

    def setUp(self):
        cache = ROOT / ".cache"
        cache.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=cache, prefix="upgrade-")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.repo = self.work / "member project"
        self.repo.mkdir()
        self.env = dict(os.environ, GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0")
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("remote", "add", "origin", ORIGIN)
        (self.repo / ".gitignore").write_text(".env\noutputs/\n*.local\n")
        (self.repo / "scripts").mkdir()
        (self.repo / "scripts/smoke-test.ps1").write_text(
            "Add-Content $env:TRACE smoke\nif ($env:FAIL -eq 'smoke') { exit 1 }\n"
        )
        self.code = self.repo / "source.py"
        self.code.write_text("old\n")
        self.git("add", ".")
        self.git("commit", "-qm", "old")
        self.old = self.git("rev-parse", "HEAD")
        self.code.write_text("new\n")
        (self.repo / "new.local").write_text("release\n")
        self.git("add", "-f", "source.py", "new.local")
        self.git("commit", "-qm", "new")
        self.new = self.git("rev-parse", "HEAD")
        self.git("tag", TAG)
        self.git("switch", "-q", "--detach", self.old)
        (self.repo / "outputs").mkdir()
        self.private = [self.repo / ".env", self.repo / "outputs/tasks.sqlite3"]
        for path in self.private:
            path.write_bytes(b"local-only")
        self.note = self.repo / "untracked.md"
        self.note.write_text("notes")
        self.trace = self.work / "trace"
        self.env.update(TRACE=str(self.trace), RELEASE=self.new, FAIL="", UV_PROJECT_ENVIRONMENT="")
        shutil.copyfile(SCRIPT, self.work / SCRIPT.name)
        (self.work / "install-from-github.ps1").write_text(
            "param($Tag,[switch]$VerifyOnly)\n"
            "if (!$VerifyOnly) {throw 'install forbidden'}\n"
            "[pscustomobject]@{Tag=$Tag;Commit=$env:RELEASE}\n"
        )
        # Intercept only the network fetch, using the same local repo as the tag source.
        self.driver = self.work / "driver.ps1"
        self.driver.write_text(
            "param($Tag,$ExpectedCommit,[switch]$Overwrite,$RollbackCommit,$Backup)\n"
            "$ErrorActionPreference='Stop'\n"
            "function git {\n"
            "  if ($args[2] -eq 'fetch') { $args[3] = '.' }\n"
            "  & (Get-Command git -CommandType Application | Select-Object -First 1).Source @args\n"
            "  $global:LASTEXITCODE = $LASTEXITCODE\n"
            "}\n"
            "function uv {\n"
            "  Add-Content $env:TRACE ($args -join ' ')\n"
            "  $global:LASTEXITCODE = [int]($env:FAIL -eq 'sync')\n"
            "}\n"
            "& ./upgrade-from-github.ps1 -ProjectDir './member project' @PSBoundParameters\n"
        )

    def invoke(self, *args, success=True):
        result = subprocess.run(
            ["pwsh", "-NoProfile", "-File", self.driver, *args],
            cwd=self.work,
            env=self.env,
            capture_output=True,
            encoding="utf-8",
            timeout=40,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        for path in self.private:
            self.assertEqual(path.read_bytes(), b"local-only")
        self.assertEqual(self.note.read_text(), "notes")
        return result.stdout

    def upgrade(self, *args, success=True):
        return self.invoke("-Tag", TAG, "-ExpectedCommit", self.new, *args, success=success)

    def test_overwrite_and_rollback_preserve_index_worktree_and_untracked(self):
        self.code.write_text("older work\n")
        self.git("stash", "push", "-qm", "older")
        older = self.git("rev-parse", "refs/stash")
        self.code.write_text("staged\n")
        self.git("add", "source.py")
        self.code.write_text("modified\n")
        self.upgrade(success=False)
        self.assertFalse(self.trace.exists())
        output = self.upgrade("-Overwrite")
        self.assertIn(f"UPGRADE_OK {TAG} {self.new}", output)
        self.assertEqual(self.git("rev-parse", "stash@{1}"), older)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.new)
        backup = self.git("rev-parse", "refs/stash")
        self.assertIn(backup, output)
        self.assertIn(self.old, output)
        self.assertIn("sync --locked --no-dev", self.trace.read_text())
        self.assertTrue(self.trace.read_text().endswith("smoke\n"))
        self.assertEqual(self.code.read_text(), "new\n")
        output = self.invoke("-RollbackCommit", self.old, "-Backup", backup)
        self.assertIn(f"ROLLBACK_OK {self.old}", output)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.old)
        self.assertEqual(self.git("show", ":source.py"), "staged")
        self.assertEqual(self.code.read_text(), "modified\n")
        self.assertEqual(self.git("rev-parse", "refs/stash"), backup)

    def test_collision_does_not_run_sync_or_smoke(self):
        self.code.write_text("dirty\n")
        (self.repo / "new.local").write_text("private")
        self.upgrade("-Overwrite", success=False)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.old)
        self.assertEqual((self.repo / "new.local").read_text(), "private")
        self.assertEqual(self.code.read_text(), "dirty\n")
        self.assertFalse(self.trace.exists())

    def test_wrong_release_stops_before_backup(self):
        self.code.write_text("dirty\n")
        self.env["RELEASE"] = self.old
        self.upgrade("-Overwrite", success=False)
        self.assertEqual(self.code.read_text(), "dirty\n")
        self.assertFalse(self.git("stash", "list"))
        self.assertFalse(self.trace.exists())

    def test_staged_private_config_is_never_stashed(self):
        self.git("add", "-f", ".env")
        self.upgrade("-Overwrite", success=False)
        self.assertFalse(self.git("stash", "list"))
        self.assertEqual(self.git("rev-parse", "HEAD"), self.old)
        self.assertFalse(self.trace.exists())

    def test_clean_upgrade_allows_nonconflicting_notes_without_stashing(self):
        output = self.invoke()
        self.assertIn(f"UPGRADE_OK {TAG} {self.new}", output)
        self.assertFalse(self.git("stash", "list"))
        self.assertEqual(self.code.read_text(), "new\n")

    def test_unpinned_release_must_match_fetched_tag(self):
        self.env["RELEASE"] = self.old
        self.code.write_text("local\n")
        self.invoke("-Overwrite", success=False)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.old)
        self.assertFalse(self.git("stash", "list"))
        self.assertEqual(self.code.read_text(), "local\n")
        self.assertFalse(self.trace.exists())

    def test_no_success_if_sync_or_protocol_fails(self):
        self.env["FAIL"] = "sync"
        self.assertNotIn("UPGRADE_OK", self.upgrade("-Overwrite", success=False))
        self.assertNotIn("smoke", self.trace.read_text())
        self.env["FAIL"] = "smoke"
        self.assertNotIn("UPGRADE_OK", self.upgrade("-Overwrite", success=False))
        self.assertIn("smoke", self.trace.read_text())
        self.assertFalse(self.git("stash", "list"))
