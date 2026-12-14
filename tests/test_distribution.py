import contextlib
import hashlib
import importlib.util
import io
import json
import shlex
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DistributionTests(unittest.TestCase):
    def test_failure_log_survives_windows_console_encoding(self):
        module = script("check")
        output = io.BytesIO()
        with (
            tempfile.TemporaryDirectory() as folder,
            io.TextIOWrapper(output, encoding="cp1252") as console,
        ):
            path = Path(folder) / "failed.log"
            path.write_text("队列检查失败", encoding="utf-8")
            with contextlib.redirect_stdout(console):
                module.print_failure(path)
            console.flush()
            self.assertIn("队列检查失败", output.getvalue().decode("utf-8"))

    def test_release_checksums_match_only_attached_versioned_packages(self):
        workflow = yaml.load(
            (ROOT / ".github/workflows/release.yml").read_text(), Loader=yaml.BaseLoader
        )
        command = next(
            step["run"]
            for step in workflow["jobs"]["verify"]["steps"]
            if step.get("name") == "Release checksums and record"
        )
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            dist = fixture / "dist"
            dist.mkdir()
            reports = fixture / "test-reports"
            reports.mkdir()
            (reports / "release-eligibility.json").write_text(
                json.dumps({"version": "0.2.0", "commit": "a" * 40, "ci_run": "fixture"}),
                encoding="utf-8",
            )
            names = [
                "zhenzhen_nanobanana_mcp-0.2.0-py3-none-any.whl",
                "zhenzhen_nanobanana_mcp-0.2.0.tar.gz",
            ]
            for name in names + [".gitignore", "old.whl", "SHA256SUMS", "RELEASE-NOTES.md"]:
                (dist / name).write_bytes(b"fixture")
            result = subprocess.run(
                ["pwsh", "-NoProfile", "-Command", "$ErrorActionPreference='Stop';\n" + command],
                cwd=fixture,
                capture_output=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            digest = hashlib.sha256(b"fixture").hexdigest()
            self.assertEqual(
                (dist / "SHA256SUMS").read_text(encoding="utf-8").splitlines(),
                [f"{digest}  {name}" for name in sorted(names)],
            )
            (dist / names[0]).unlink()
            missing = subprocess.run(
                ["pwsh", "-NoProfile", "-Command", "$ErrorActionPreference='Stop';\n" + command],
                cwd=fixture,
                capture_output=True,
            )
            self.assertNotEqual(missing.returncode, 0)

    def test_release_requests_canonical_repository_and_nested_urls(self):
        module = script("release")
        base = f"https://api.github.com/repos/{module.REPOSITORY}"
        with patch.dict(module.os.environ, {"GH_TOKEN": "fake-test-token"}):
            for path in ("", "environments/release", "actions/workflows/ci.yml/runs?per_page=100"):
                with patch.object(module, "urlopen") as open_request:
                    open_request.return_value.__enter__.return_value = io.BytesIO(b"{}")
                    self.assertEqual(module.api(path), {})
                    request = open_request.call_args.args[0]
                    self.assertEqual(request.full_url, base + (f"/{path}" if path else ""))
                    self.assertEqual(open_request.call_args.kwargs["timeout"], 30)

    def test_ci_security_and_release_boundary(self):
        for name in ("ci", "release"):
            data = yaml.load(
                (ROOT / f".github/workflows/{name}.yml").read_text(), Loader=yaml.BaseLoader
            )
            self.assertEqual(data["permissions"], {"contents": "read"})
            self.assertNotIn("pull_request_target", data["on"])
            for job in data["jobs"].values():
                # GitHub resolves job env before a runner exists; runner.temp here rejects the YAML.
                self.assertNotIn("runner.", json.dumps(job.get("env", {})))
                for step in job["steps"]:
                    if "uses" in step:
                        self.assertRegex(step["uses"], r"^[\w-]+/[\w-]+@[a-f0-9]{40}$")
                    self.assertNotIn("continue-on-error", step)
        release = yaml.load(
            (ROOT / ".github/workflows/release.yml").read_text(), Loader=yaml.BaseLoader
        )
        self.assertEqual(release["jobs"]["publish"]["environment"], "release")
        self.assertEqual(release["jobs"]["publish"]["permissions"], {"contents": "write"})
        publish_commands = [s.get("run", "") for s in release["jobs"]["publish"]["steps"]]
        creation = [
            shlex.split(line)
            for command in publish_commands
            for line in command.splitlines()
            if line.strip().startswith("gh release create ")
        ]
        self.assertEqual(len(creation), 1)
        self.assertIn("--draft", creation[0])
        self.assertTrue(all("gh release edit" not in command for command in publish_commands))
        ci = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(ci["jobs"]["quality"]["runs-on"], "windows-latest")
        self.assertEqual(
            ci["on"],
            {"push": {"branches": ["dev", "main"]}, "pull_request": {"branches": ["main"]}},
        )
        self.assertEqual(ci["jobs"]["quality"]["name"], "quality")
        commands = [s.get("run", "") for s in ci["jobs"]["quality"]["steps"]]
        self.assertEqual(sum("scripts/check.py --profile" in c for c in commands), 1)
        self.assertNotIn("--profile release", str(ci))
        branch = next(s for s in ci["jobs"]["quality"]["steps"] if "CI_PROFILE" in s.get("env", {}))
        self.assertEqual(branch["env"]["CI_PROFILE"], "${{ github.base_ref || github.ref_name }}")
        self.assertIn(
            "github.event.pull_request.base.sha || github.event.before", branch["env"]["CI_BASE"]
        )
        self.assertIn("--profile $env:CI_PROFILE --base $env:CI_BASE", branch["run"])
        self.assertIn("scripts/check.py --profile release", str(release["jobs"]["verify"]))
        steps = release["jobs"]["verify"]["steps"]
        first_checkout = next(s for s in steps if s.get("uses", "").startswith("actions/checkout@"))
        self.assertEqual(first_checkout["with"]["ref"], "${{ github.sha }}")
        self.assertLess(
            next(i for i, s in enumerate(steps) if s.get("id") == "eligibility"),
            next(
                i
                for i, s in enumerate(steps)
                if s.get("with", {}).get("ref") == "${{ inputs.commit_sha }}"
            ),
        )

    def test_ci_profiles_and_document_scope(self):
        check = script("check")
        self.assertTrue(
            check.docs_only(
                [
                    "README.md",
                    "MANUAL.md",
                    "docs/notes.md",
                    "specs/002-github-distribution/tasks.md",
                    "changes/v041-manual/.spec-superflow.yaml",
                    "changes/v041-manual/.superpowers/sdd/workflow-selection.json",
                ]
            )
        )
        for other in (
            "src/api.py",
            ".github/workflows/ci.yml",
            "scripts/check.py",
            "uv.lock",
            "specs/example/contracts/mcp.json",
            "tests/test_upgrade.py",
        ):
            self.assertFalse(check.docs_only(["MANUAL.md", other]))
        self.assertFalse(check.docs_only([]))
        with patch.object(check.subprocess, "run") as diff:
            self.assertFalse(check.documentation_change("0" * 40))
            diff.assert_not_called()
            diff.return_value = subprocess.CompletedProcess([], 1, b"README.md\0")
            self.assertFalse(check.documentation_change("a" * 40))
            diff.return_value = subprocess.CompletedProcess([], 0, b"README.md\0src/api.py\0")
            self.assertFalse(check.documentation_change("a" * 40))
            diff.return_value = subprocess.CompletedProcess([], 0, b"README.md\0MANUAL.md\0")
            self.assertTrue(check.documentation_change("a" * 40))
            self.assertIn("--no-renames", diff.call_args.args[0])
        self.assertEqual(list(check.steps_for("dev")), ["unit", "component"])
        self.assertEqual(list(check.steps_for("main")), ["contracts", "integration", "protocol"])
        self.assertEqual(list(check.steps_for("dev", True)), ["unit", "component"])
        self.assertEqual(list(check.steps_for("main", True)), ["contracts", "integration"])
        self.assertEqual(
            list(check.steps_for("release")),
            [
                "format",
                "lint",
                "types",
                "unit",
                "coverage",
                "docs",
                "contracts",
                "security",
                "build",
                "protocol",
                "member-install",
            ],
        )
        with self.assertRaises(ValueError):
            check.steps_for("feature")

    def test_branch_groups_keep_load_for_release(self):
        from run_group import group_for

        for name, group in (
            ("test_config.CredentialTests.test_invalid", "unit"),
            ("test_service.AdapterTests.test_new", "component"),
            ("test_tasks.TaskTests.test_two_stdio_protocols", "integration"),
            ("test_upgrade.UpgradeTests.test_overwrite", "integration"),
            ("test_reliability.ReliabilityTests.test_three_processes_load", "release"),
            ("test_reliability.ReliabilityTests.test_twenty_item_stdio", "release"),
        ):
            self.assertEqual(group_for(name), group)
        check = script("check")
        self.assertIn("discover", check.steps_for("release", True)["unit"])
        self.assertNotIn("coverage", check.steps_for("dev"))
        self.assertNotIn("build", check.steps_for("main"))

    def test_release_ci_requires_exact_default_branch_commit(self):
        module = script("release")
        good = {
            "head_sha": "a" * 40,
            "head_branch": "main",
            "event": "push",
            "status": "completed",
            "conclusion": "success",
        }
        self.assertIs(module.select_ci([good], "a" * 40, "main"), good)
        for field, value in (
            ("head_sha", "b" * 40),
            ("head_branch", "feature"),
            ("event", "pull_request"),
            ("conclusion", "skipped"),
            ("status", "in_progress"),
        ):
            self.assertIsNone(module.select_ci([{**good, field: value}], "a" * 40, "main"))

    def test_ignore_positive_and_negative_examples(self):
        ignored = [
            ".env",
            ".env.backup",
            "keys/private.env",
            ".venv/x",
            ".cache/x",
            "dist/x",
            "test-reports/unit.log",
            "outputs/batches.sqlite3",
            "outputs/" + "a" * 32 + "/01_01.png",
        ]
        public = [
            "tests/test_distribution.py",
            "tests/fixtures/sample.json",
            "uv.lock",
            ".github/workflows/ci.yml",
            ".env.example",
            "docs/ENGINEERING-GUIDE.md",
            "specs/002-github-distribution/spec.md",
            "outputs/README.md",
            "outputs/templates/poster.json",
        ]
        for path in ignored + public:
            result = subprocess.run(
                ["git", "check-ignore", "--no-index", "-q", "--", path], cwd=ROOT
            )
            self.assertEqual(result.returncode, 0 if path in ignored else 1, path)

    def test_release_refuses_unprotected_environment(self):
        module = script("release")
        with patch.dict(
            module.os.environ,
            {
                "TARGET_SHA": "a" * 40,
                "GITHUB_REPOSITORY": module.REPOSITORY,
                "GITHUB_REF": "refs/heads/main",
            },
        ):
            for environment in (None, {"protection_rules": []}):
                with patch.object(
                    module, "api", side_effect=[{"default_branch": "main"}, environment]
                ):
                    with self.assertRaisesRegex(SystemExit, "require reviewers"):
                        module.main()

    def test_secret_scan_rejects_files_and_values_without_printing_values(self):
        module = script("security-check")
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            secret = "ghp_" + "x" * 40
            for name, text in (
                ("private.env", "private-not-real"),
                ("source.py", secret),
                (".env.example", "ZHENZHEN_NANOBANANA_API_KEY=private-not-real"),
            ):
                (fixture / name).write_text(text, encoding="utf-8")
                output = io.StringIO()
                with (
                    patch.object(module, "ROOT", fixture),
                    patch.object(module, "candidate_paths", return_value=[name]),
                ):
                    with contextlib.redirect_stderr(output), self.assertRaises(SystemExit):
                        module.scan()
                self.assertNotIn(secret, output.getvalue())
                self.assertNotIn("private-not-real", output.getvalue())
            (fixture / ".env.example").write_text(
                "ZHENZHEN_NANOBANANA_API_KEY=\n", encoding="utf-8"
            )
            with (
                patch.object(module, "ROOT", fixture),
                patch.object(module, "candidate_paths", return_value=[".env.example"]),
            ):
                module.scan()

    def test_installer_has_safe_no_release_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "check.ps1"
            test.write_text(
                "param($Installer,$Destination)\n"
                "function Invoke-RestMethod { throw 'No release fixture' }\n"
                "try { & $Installer -InstallRoot $Destination; throw 'Unexpected success' }\n"
                "catch { if ($_.Exception.Message -notlike '*停止安装*') { throw } }\n"
                "if (Test-Path -LiteralPath (Join-Path $Destination 'zhenzhen-nanobanana-mcp')) { throw 'Created an install without release evidence' }\n",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [
                    "pwsh",
                    "-NoProfile",
                    "-File",
                    str(test),
                    str(ROOT / "scripts/install-from-github.ps1"),
                    directory,
                ],
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))

    def test_repository_metadata_and_member_license(self):
        self.assertIn("LICENSE", json.loads((ROOT / "user-files.json").read_text()))
        origin = subprocess.check_output(
            ["git", "remote", "get-url", "origin"], cwd=ROOT, text=True
        ).strip()
        self.assertEqual(
            origin.removesuffix(".git"),
            "https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp",
        )

    def test_verify_only_release_evidence_in_binary_json_asset(self):
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "verify.ps1"
            test.write_text(
                r"""param($Installer,$Destination)
$ErrorActionPreference = 'Stop'
$global:FixtureSha = 'a' * 40
function Invoke-RestMethod {
  param($Uri,$Headers)
  if ($Uri -like '*/releases/latest') {
    return @{tag_name='v0.1.0';draft=$false;prerelease=$false;assets=@(@{name='release-eligibility.json';browser_download_url='https://example.test/evidence'})}
  }
  if ($Uri -like '*/actions/runs/7/jobs*') { return @{jobs=@(@{name='quality';conclusion='success'})} }
  if ($Uri -like '*/actions/runs/7') { return @{status='completed';conclusion='success';head_sha=$global:FixtureSha;head_branch='main';event='push';path='.github/workflows/ci.yml'} }
  return @{default_branch='main'}
}
function Invoke-WebRequest {
  param($Uri)
  $Body = @{tag='v0.1.0';version='0.1.0';commit=$global:FixtureSha;ci_run='https://github.com/tsyecommercialdesigner-cloud/zhenzhen-nanobanana-mcp/actions/runs/7'} | ConvertTo-Json
  return @{Content=[Text.Encoding]::UTF8.GetBytes($Body)}
}
$Result = & $Installer -VerifyOnly -InstallRoot $Destination
if ($Result.Tag -cne 'v0.1.0' -or $Result.Commit -cne $global:FixtureSha) { throw 'Invalid evidence result' }
if (Test-Path -LiteralPath (Join-Path $Destination 'zhenzhen-nanobanana-mcp')) { throw 'VerifyOnly wrote an installation' }
""",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [
                    "pwsh",
                    "-NoProfile",
                    "-File",
                    str(test),
                    str(ROOT / "scripts/install-from-github.ps1"),
                    directory,
                ],
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))

    def test_installer_refuses_draft_before_download_or_install(self):
        with tempfile.TemporaryDirectory() as directory:
            test = Path(directory) / "draft.ps1"
            test.write_text(
                r"""param($Installer,$Destination)
$ErrorActionPreference = 'Stop'
function Invoke-RestMethod {
  param($Uri,$Headers)
  return @{tag_name='v0.2.0';draft=$true;prerelease=$false;assets=@()}
}
function Invoke-WebRequest { throw 'must not download a draft asset' }
$rejected = $false
try { & $Installer -InstallRoot $Destination }
catch {
  if ($_.Exception.Message -notmatch '不能安装草稿') { throw }
  $rejected = $true
}
if (!$rejected) { throw 'Draft accepted' }
if (Test-Path -LiteralPath (Join-Path $Destination 'zhenzhen-nanobanana-mcp')) {
  throw 'Draft created an installation'
}
""",
                encoding="utf-8",
            )
            completed = subprocess.run(
                [
                    "pwsh",
                    "-NoProfile",
                    "-File",
                    str(test),
                    str(ROOT / "scripts/install-from-github.ps1"),
                    directory,
                ],
                capture_output=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))
