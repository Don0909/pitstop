"""SQLite store for runs, jobs and steps. Schema changes go through MIGRATIONS.

A run is stored once per attempt: a re-run that turns a failure into a success
keeps both rows, which is how flaky runs are found later.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

MIGRATIONS = [
    """
    CREATE TABLE runs (
        repo TEXT NOT NULL,
        run_id INTEGER NOT NULL,
        attempt INTEGER NOT NULL,
        workflow TEXT NOT NULL,
        workflow_path TEXT,
        event TEXT,
        branch TEXT,
        head_sha TEXT NOT NULL,
        title TEXT,
        conclusion TEXT,
        created_at TEXT NOT NULL,
        started_at TEXT,
        updated_at TEXT,
        PRIMARY KEY (repo, run_id, attempt)
    );
    CREATE INDEX runs_by_created ON runs (repo, created_at);
    CREATE TABLE jobs (
        job_id INTEGER PRIMARY KEY,
        repo TEXT NOT NULL,
        run_id INTEGER NOT NULL,
        attempt INTEGER NOT NULL,
        name TEXT NOT NULL,
        conclusion TEXT,
        started_at TEXT,
        completed_at TEXT,
        FOREIGN KEY (repo, run_id, attempt) REFERENCES runs (repo, run_id, attempt)
    );
    CREATE INDEX jobs_by_run ON jobs (repo, run_id, attempt);
    CREATE TABLE steps (
        job_id INTEGER NOT NULL REFERENCES jobs (job_id),
        number INTEGER NOT NULL,
        name TEXT NOT NULL,
        conclusion TEXT,
        started_at TEXT,
        completed_at TEXT,
        PRIMARY KEY (job_id, number)
    );
    """,
]


def connect(path: Path | str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    migrate(connection)
    return connection


def migrate(connection: sqlite3.Connection) -> None:
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        with connection:
            connection.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")


def has_attempt(connection: sqlite3.Connection, repo: str, run_id: int, attempt: int) -> bool:
    row = connection.execute(
        "SELECT 1 FROM runs WHERE repo = ? AND run_id = ? AND attempt = ?", (repo, run_id, attempt)
    ).fetchone()
    return row is not None


def latest_created_at(connection: sqlite3.Connection, repo: str) -> str | None:
    return connection.execute("SELECT MAX(created_at) FROM runs WHERE repo = ?", (repo,)).fetchone()[0]


def save_attempt(connection: sqlite3.Connection, repo: str, run: dict, jobs: list[dict]) -> None:
    """Store one finished attempt of a run with its jobs and steps, all or nothing."""
    with connection:
        connection.execute(
            """
            INSERT INTO runs (repo, run_id, attempt, workflow, workflow_path, event, branch, head_sha,
                              title, conclusion, created_at, started_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (repo, run_id, attempt) DO UPDATE SET
                conclusion = excluded.conclusion, updated_at = excluded.updated_at
            """,
            (
                repo,
                run["id"],
                run["run_attempt"],
                run["name"],
                run["path"],
                run["event"],
                run["head_branch"],
                run["head_sha"],
                run["display_title"],
                run["conclusion"],
                run["created_at"],
                run["run_started_at"],
                run["updated_at"],
            ),
        )
        for job in jobs:
            connection.execute(
                """
                INSERT INTO jobs (job_id, repo, run_id, attempt, name, conclusion, started_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (job_id) DO UPDATE SET
                    conclusion = excluded.conclusion, completed_at = excluded.completed_at
                """,
                (
                    job["id"],
                    repo,
                    run["id"],
                    run["run_attempt"],
                    job["name"],
                    job["conclusion"],
                    job["started_at"],
                    job["completed_at"],
                ),
            )
            connection.executemany(
                """
                INSERT INTO steps (job_id, number, name, conclusion, started_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (job_id, number) DO UPDATE SET
                    conclusion = excluded.conclusion, completed_at = excluded.completed_at
                """,
                [
                    (job["id"], s["number"], s["name"], s["conclusion"], s["started_at"], s["completed_at"])
                    for s in job["steps"]
                ],
            )
