"""One report per repository: as text for the terminal, as JSON for the dashboard."""

from __future__ import annotations

import sqlite3
from dataclasses import asdict

from .flaky import flaky_jobs, flaky_runs
from .metrics import Timing, job_timings, run_timings, step_timings


def build_report(connection: sqlite3.Connection, repo: str, top_steps: int = 10) -> dict:
    flaky = flaky_runs(connection, repo)
    attempts = connection.execute("SELECT COUNT(*) FROM runs WHERE repo = ?", (repo,)).fetchone()[0]
    first, last = connection.execute(
        "SELECT MIN(created_at), MAX(created_at) FROM runs WHERE repo = ?", (repo,)
    ).fetchone()
    return {
        "repo": repo,
        "attempts": attempts,
        "from": first,
        "to": last,
        "workflows": [asdict(t) for t in run_timings(connection, repo)],
        "jobs": [asdict(t) for t in job_timings(connection, repo)],
        "slowest_steps": [asdict(t) for t in step_timings(connection, repo, top=top_steps)],
        "flaky_runs": [asdict(f) for f in flaky],
        "flaky_jobs": [{"workflow": w, "job": j, "flaky_runs": n} for w, j, n in flaky_jobs(flaky)],
    }


def _table(rows: list[list[str]]) -> str:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ["  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows]
    lines.insert(1, "  ".join("-" * width for width in widths))
    return "\n".join(lines)


def _timing_rows(timings: list[dict], name: str) -> list[list[str]]:
    rows = [[name, "runs", "p50 s", "p90 s", "max s", "failed"]]
    for t in timings:
        label = " / ".join(part for part in (t["workflow"], t["job"], t["step"]) if part)
        rows.append([label, str(t["samples"]), f"{t['p50']:.0f}", f"{t['p90']:.0f}", f"{t['max']:.0f}", str(t["failures"])])
    return rows


def format_text(report: dict) -> str:
    parts = [f"{report['repo']}: {report['attempts']} run attempts, {report['from']} to {report['to']}"]
    if report["workflows"]:
        parts.append("Workflows (wall time)\n" + _table(_timing_rows(report["workflows"], "workflow")))
    if report["jobs"]:
        parts.append("Jobs\n" + _table(_timing_rows(report["jobs"], "job")))
    if report["slowest_steps"]:
        rows = _timing_rows(report["slowest_steps"], "step")
        rows[0].append("of job")
        for row, t in zip(rows[1:], report["slowest_steps"]):
            row.append(f"{t['share_of_job']:.0%}" if t["share_of_job"] is not None else "")
        parts.append("Slowest steps\n" + _table(rows))
    if report["flaky_runs"]:
        rows = [["failed at", "workflow", "kind", "jobs"]]
        rows += [[f["failed_at"], f["workflow"], f["kind"], ", ".join(f["jobs"])] for f in report["flaky_runs"]]
        parts.append("Flaky runs\n" + _table(rows))
    else:
        parts.append("Flaky runs: none found")
    return "\n\n".join(parts) + "\n"


__all__ = ["Timing", "build_report", "format_text"]
