"""Flaky runs: the same code fails, then passes, with nothing changed in between.

Two ways that shows up in the history:
- re-run: one run whose failed attempt passes when re-run;
- same commit: another run of the same workflow, event and commit passes.
A failure followed by a pass on a different commit is a fix, not a flake.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from dataclasses import dataclass, field

from .metrics import _labels


@dataclass
class FlakyRun:
    workflow: str
    event: str
    head_sha: str
    kind: str  # "re-run" or "same commit"
    failed_run: int
    failed_attempt: int
    passed_run: int
    passed_attempt: int
    failed_at: str
    jobs: list[str] = field(default_factory=list)


def _job_results(connection: sqlite3.Connection, repo: str, run_id: int, attempt: int) -> dict[str, str]:
    rows = connection.execute(
        "SELECT name, conclusion FROM jobs WHERE repo = ? AND run_id = ? AND attempt = ?", (repo, run_id, attempt)
    )
    return dict(rows.fetchall())


def flaky_runs(connection: sqlite3.Connection, repo: str) -> list[FlakyRun]:
    labels = _labels(connection, repo)
    rows = connection.execute(
        """
        SELECT workflow_path, event, head_sha, run_id, attempt, conclusion, created_at
        FROM runs
        WHERE repo = ? AND conclusion IN ('success', 'failure')
        ORDER BY workflow_path, event, head_sha, created_at, run_id, attempt
        """,
        (repo,),
    ).fetchall()
    found: list[FlakyRun] = []
    last_failure = None
    previous_key = None
    for path, event, sha, run_id, attempt, conclusion, created_at in rows:
        key = (path, event, sha)
        if key != previous_key:
            last_failure, previous_key = None, key
        if conclusion == "failure":
            last_failure = (run_id, attempt, created_at)
            continue
        if last_failure is None:
            continue
        failed_run, failed_attempt, failed_at = last_failure
        failed_jobs = _job_results(connection, repo, failed_run, failed_attempt)
        passed_jobs = _job_results(connection, repo, run_id, attempt)
        jobs = sorted(name for name, result in failed_jobs.items() if result == "failure" and passed_jobs.get(name) == "success")
        found.append(
            FlakyRun(
                workflow=labels[path],
                event=event,
                head_sha=sha,
                kind="re-run" if failed_run == run_id else "same commit",
                failed_run=failed_run,
                failed_attempt=failed_attempt,
                passed_run=run_id,
                passed_attempt=attempt,
                failed_at=failed_at,
                jobs=jobs or sorted(n for n, r in failed_jobs.items() if r == "failure"),
            )
        )
        last_failure = None
    return sorted(found, key=lambda f: f.failed_at, reverse=True)


def flaky_jobs(found: list[FlakyRun]) -> list[tuple[str, str, int]]:
    """(workflow, job, how many flaky runs it caused), most first."""
    counts = Counter((f.workflow, job) for f in found for job in f.jobs)
    return [(workflow, job, n) for (workflow, job), n in counts.most_common()]
