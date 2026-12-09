"""Where the time goes: typical (p50) and slow (p90) times per workflow, job and step.

Workflows are grouped by file path, not by name: GitHub's own workflows
(code scanning, Dependabot) get a new name on every run, their path stays.
Only jobs and steps that really ran count: a skipped or cancelled job takes
no time and would drag the numbers down.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

RAN = ("success", "failure")


def seconds(start: str | None, end: str | None) -> float | None:
    if not start or not end:
        return None
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def percentile(values: list[float], q: float) -> float:
    """Linear interpolation between the closest ranks, as spreadsheets do."""
    if not values:
        raise ValueError("percentile of no values")
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def workflow_label(name: str, path: str | None) -> str:
    if path and not path.startswith(".github/"):
        return path.removeprefix("dynamic/")
    return name


@dataclass
class Timing:
    workflow: str
    job: str | None
    step: str | None
    samples: int
    p50: float
    p90: float
    max: float
    failures: int = 0
    share_of_job: float | None = None

    @classmethod
    def of(cls, workflow: str, job: str | None, step: str | None, durations: list[float], failures: int = 0):
        return cls(
            workflow=workflow,
            job=job,
            step=step,
            samples=len(durations),
            p50=round(percentile(durations, 0.5), 1),
            p90=round(percentile(durations, 0.9), 1),
            max=round(max(durations), 1),
            failures=failures,
        )


def _labels(connection: sqlite3.Connection, repo: str) -> dict[str, str]:
    """Latest name of each workflow path."""
    rows = connection.execute(
        "SELECT workflow_path, workflow FROM runs WHERE repo = ? ORDER BY created_at", (repo,)
    ).fetchall()
    return {path: workflow_label(name, path) for path, name in rows}


def run_timings(connection: sqlite3.Connection, repo: str) -> list[Timing]:
    """Wall-clock time of whole runs, from start to last update, per workflow."""
    labels = _labels(connection, repo)
    groups: dict[str, tuple[list[float], int]] = {}
    for path, conclusion, start, end in connection.execute(
        "SELECT workflow_path, conclusion, started_at, updated_at FROM runs WHERE repo = ?", (repo,)
    ):
        if conclusion not in RAN or (duration := seconds(start, end)) is None:
            continue
        durations, failures = groups.get(path, ([], 0))
        durations.append(duration)
        groups[path] = (durations, failures + (conclusion == "failure"))
    timings = [Timing.of(labels[p], None, None, d, f) for p, (d, f) in groups.items()]
    return sorted(timings, key=lambda t: t.p50, reverse=True)


def job_timings(connection: sqlite3.Connection, repo: str) -> list[Timing]:
    labels = _labels(connection, repo)
    groups: dict[tuple[str, str], tuple[list[float], int]] = {}
    for path, job, conclusion, start, end in connection.execute(
        """
        SELECT r.workflow_path, j.name, j.conclusion, j.started_at, j.completed_at
        FROM jobs j JOIN runs r USING (repo, run_id, attempt)
        WHERE j.repo = ?
        """,
        (repo,),
    ):
        if conclusion not in RAN or (duration := seconds(start, end)) is None:
            continue
        durations, failures = groups.get((path, job), ([], 0))
        durations.append(duration)
        groups[(path, job)] = (durations, failures + (conclusion == "failure"))
    timings = [Timing.of(labels[p], job, None, d, f) for (p, job), (d, f) in groups.items()]
    return sorted(timings, key=lambda t: t.p50, reverse=True)


def step_timings(connection: sqlite3.Connection, repo: str, top: int | None = None) -> list[Timing]:
    """Steps by typical time, each with its share of its job's typical time."""
    labels = _labels(connection, repo)
    job_p50 = {(t.workflow, t.job): t.p50 for t in job_timings(connection, repo)}
    groups: dict[tuple[str, str, str], tuple[list[float], int]] = {}
    for path, job, step, conclusion, start, end in connection.execute(
        """
        SELECT r.workflow_path, j.name, s.name, s.conclusion, s.started_at, s.completed_at
        FROM steps s JOIN jobs j USING (job_id) JOIN runs r USING (repo, run_id, attempt)
        WHERE j.repo = ? AND j.conclusion IN ('success', 'failure')
        """,
        (repo,),
    ):
        if conclusion not in RAN or (duration := seconds(start, end)) is None:
            continue
        durations, failures = groups.get((path, job, step), ([], 0))
        durations.append(duration)
        groups[(path, job, step)] = (durations, failures + (conclusion == "failure"))
    timings = []
    for (path, job, step), (durations, failures) in groups.items():
        timing = Timing.of(labels[path], job, step, durations, failures)
        whole = job_p50.get((timing.workflow, job))
        timing.share_of_job = round(timing.p50 / whole, 2) if whole else None
        timings.append(timing)
    timings.sort(key=lambda t: t.p50, reverse=True)
    return timings[:top] if top else timings
