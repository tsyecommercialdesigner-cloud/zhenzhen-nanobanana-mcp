"""Windows checks by target branch. Only release verification runs the full suite."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def print_failure(path: Path):
    tail = path.read_text(encoding="utf-8")[-12000:]
    # Windows runners may default to a code page that cannot print Chinese logs.
    try:
        print(tail)
    except UnicodeEncodeError:
        sys.stdout.buffer.write((tail + "\n").encode("utf-8"))
        sys.stdout.buffer.flush()


def docs_only(paths):
    # Limit shortcuts to prose and the two SDD receipt files that accompany it.
    return bool(paths) and all(
        re.fullmatch(
            r"README\.md|MANUAL\.md|(?:docs|specs)/.+\.md|"
            r"changes/[^/]+/(?:\.spec-superflow\.yaml|\.superpowers/sdd/workflow-selection\.json)",
            path,
        )
        for path in paths
    )


def documentation_change(base):
    if not base or not re.fullmatch("[0-9a-f]{40}", base) or base == "0" * 40:
        return False
    diff = subprocess.run(
        ["git", "diff", "--name-only", "-z", "--no-renames", base, "HEAD", "--"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
    )
    if diff.returncode:
        return False
    return docs_only(diff.stdout.decode("utf-8", errors="replace").rstrip("\0").split("\0"))


def steps_for(profile, documentation=False):
    python = sys.executable
    distribution = "test_distribution.DistributionTests."
    docs = [python, "scripts/check-docs.py"]

    def group(name):
        return [python, "tests/run_group.py", name]

    if profile == "dev":
        if documentation:
            return {
                "unit": [
                    python,
                    "-m",
                    "unittest",
                    distribution + "test_ci_profiles_and_document_scope",
                ],
                "component": docs,
            }
        return {"unit": group("unit"), "component": group("component")}
    if profile == "main":
        if documentation:
            return {
                "contracts": docs,
                "integration": [
                    python,
                    "-m",
                    "unittest",
                    distribution + "test_verify_only_release_evidence_in_binary_json_asset",
                    distribution + "test_installer_refuses_draft_before_download_or_install",
                ],
            }
        return {
            "contracts": [python, "scripts/export-contracts.py", "--check"],
            "integration": group("integration"),
            "protocol": [python, "-m", "zhenzhen_nanobanana_mcp.smoke"],
        }
    if profile != "release":
        raise ValueError(f"Unknown profile: {profile}")
    reports = ROOT / "test-reports"
    return dict(release_steps(python, reports))


def release_steps(python, reports):
    return [
        ("format", [python, "-m", "ruff", "format", "--check", "src", "tests", "scripts"]),
        ("lint", [python, "-m", "ruff", "check", "src", "tests", "scripts"]),
        ("types", [python, "-m", "mypy"]),
        (
            "unit",
            [
                python,
                "-m",
                "coverage",
                "run",
                "--source=src",
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
            ],
        ),
        ("coverage", [python, "-m", "coverage", "xml", "-o", str(reports / "coverage.xml")]),
        ("docs", [python, "scripts/check-docs.py"]),
        ("contracts", [python, "scripts/export-contracts.py", "--check"]),
        ("security", [python, "scripts/security-check.py"]),
        ("build", ["uv", "build", "--no-build-isolation"]),
        ("protocol", [python, "-m", "zhenzhen_nanobanana_mcp.smoke"]),
        ("member-install", [python, "scripts/verify-install.py"]),
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=("dev", "main", "release"), default="dev")
    parser.add_argument("--base", help="Base commit of the push or PR")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ.setdefault(
        "UV_CACHE_DIR", str(Path(tempfile.gettempdir()) / "nanobanana-check-cache")
    )
    reports = ROOT / "test-reports"
    reports.mkdir(exist_ok=True)
    documentation = args.profile != "release" and documentation_change(args.base)
    steps = steps_for(args.profile, documentation)
    print(f"Profile: {args.profile}, docs only: {documentation}", flush=True)
    (reports / "profile.json").write_text(
        json.dumps({"profile": args.profile, "docs_only": documentation, "steps": list(steps)}),
        encoding="utf-8",
    )
    results = []
    for name, command in steps.items():
        print(f"Checking {name}...", flush=True)
        with (reports / f"{name}.log").open("w", encoding="utf-8") as stream:
            completed = subprocess.run(
                command,
                cwd=ROOT / "tests" if command[1:3] == ["-m", "unittest"] else ROOT,
                stdout=stream,
                stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )
        results.append({"check": name, "exit_code": completed.returncode})
        (reports / "checks.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        if completed.returncode:
            print_failure(reports / f"{name}.log")
            raise SystemExit(completed.returncode)
    print("All required local checks passed. This is not evidence of a GitHub run or release.")


if __name__ == "__main__":
    main()
