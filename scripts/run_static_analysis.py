from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports"
REPORT_PATH = REPORT_DIR / "static-analysis-report.md"
REPORT_JSON_PATH = REPORT_DIR / "static-analysis-report.json"

_EXTRA_PATH = [
    str(Path(sys.executable).parent),
    str(Path.home() / ".local" / "bin"),
]
os.environ["PATH"] = os.pathsep.join(_EXTRA_PATH + [os.environ.get("PATH", "")])

CHECKS: list[tuple[str, list[str]]] = [
    (
        "black (formatting, --check --diff)",
        ["black", "--check", "--diff", "src", "tests", "scripts"],
    ),
    (
        "flake8 (style; cognitive-complexity rule ignored)",
        ["flake8", "src", "--extend-ignore=CCR001,E203,W503"],
    ),
    (
        "flake8-cognitive-complexity (max 7)",
        ["flake8", "src", "--select=CCR001", "--max-cognitive-complexity=7"],
    ),
    ("pyrefly (static typing)", ["pyrefly", "check"]),
    (
        "vulture (dead code in src, whitelist applied)",
        ["vulture", "src", "vulture_whitelist.py", "--min-confidence", "60"],
    ),
    ("bandit (security scan of src)", ["bandit", "-r", "src"]),
    ("pytest (unit and integration tests)", [sys.executable, "-m", "pytest", "-q"]),
]

INFORMATIONAL_CHECKS: list[tuple[str, list[str]]] = [
    (
        "vulture on tests (informational, false positives expected)",
        ["vulture", "tests", "--min-confidence", "60"],
    ),
    ("bandit on tests (informational)", ["bandit", "-r", "tests"]),
]


def run(command: list[str]) -> tuple[int, str, float]:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        output = completed.stdout
        if completed.stderr:
            output += completed.stderr
        status = completed.returncode
    except FileNotFoundError as error:
        output = f"Command not found: {error}"
        status = 127
    duration = time.monotonic() - started
    return status, output.rstrip(), duration


def fence(output: str) -> str:
    return "```text\n" + (output if output else "(no output)") + "\n```"


def main() -> int:
    REPORT_DIR.mkdir(exist_ok=True)
    results: list[tuple[str, int, str, float]] = []

    for title, command in CHECKS:
        print(f"==> {title}: {' '.join(command)}", flush=True)
        status, output, duration = run(command)
        results.append((title, status, output, duration))
        print(output, flush=True)
        print(f"<== exit code {status}", flush=True)

    informational = []
    for title, command in INFORMATIONAL_CHECKS:
        print(f"==> {title}: {' '.join(command)}", flush=True)
        status, output, duration = run(command)
        informational.append((title, status, output, duration))
        print(output, flush=True)
        print(f"<== exit code {status}", flush=True)

    failed = [title for title, status, _, _ in results if status != 0]
    overall = "PASSED" if not failed else "FAILED"
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    commit = os.getenv("GITHUB_SHA", "local")
    ref = os.getenv("GITHUB_REF_NAME", "local")

    lines: list[str] = [
        "# Static analysis report",
        "",
        f"- Generated: {generated}",
        f"- Commit: `{commit}`",
        f"- Ref: `{ref}`",
        f"- Overall status: **{overall}**",
        "",
        "## Summary",
        "",
        "| # | Check | Status | Exit code | Duration, s |",
        "|---|-------|--------|-----------|-------------|",
    ]
    for index, (title, status, _, duration) in enumerate(results, start=1):
        mark = "PASS" if status == 0 else "FAIL"
        lines.append(f"| {index} | {title} | {mark} | {status} | {duration:.2f} |")
    lines.append("")

    for index, (title, status, output, duration) in enumerate(results, start=1):
        mark = "PASS" if status == 0 else "FAIL"
        lines.extend(
            [
                f"## {index}. {title}",
                "",
                f"**Status:** {mark} (exit code {status}, {duration:.2f} s)",
                "",
                fence(output),
                "",
            ]
        )

    lines.extend(["## Additional informational analysis", ""])
    for title, status, output, _ in informational:
        lines.extend([f"### {title}", "", fence(output), ""])

    report = "\n".join(lines)
    REPORT_PATH.write_text(report, encoding="utf-8")

    payload = {
        "generated": generated,
        "commit": commit,
        "ref": ref,
        "overall_status": overall,
        "total_checks": len(results),
        "passed_checks": len(results) - len(failed),
        "failed_checks": failed,
        "checks": [
            {
                "name": title,
                "command": " ".join(command),
                "status": "PASS" if status == 0 else "FAIL",
                "exit_code": status,
                "duration_seconds": round(duration, 2),
            }
            for (title, status, _, duration), (_, command) in zip(results, CHECKS)
        ],
        "informational": [
            {
                "name": title,
                "command": " ".join(command),
                "exit_code": status,
                "duration_seconds": round(duration, 2),
                "note": "not gating; false positives are explained in REPORT.md",
            }
            for (title, status, _, duration), (_, command) in zip(
                informational, INFORMATIONAL_CHECKS
            )
        ],
    }
    REPORT_JSON_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    summary_path = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(report)

    print(f"Report written to {REPORT_PATH}", flush=True)
    print(f"Structured JSON written to {REPORT_JSON_PATH}", flush=True)
    if failed:
        print("Failed checks: " + ", ".join(failed), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
