"""Incremental collection: store every finished attempt of every run, once.

Listing runs costs one request per 100 runs, so the whole history is walked
each time and only attempts not stored yet cost more requests. If the rate
limit is hit halfway, what was saved stays saved and the next collection
picks up the rest.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from . import store
from .github import GitHubClient, RateLimited


@dataclass
class CollectResult:
    saved: int = 0
    already_stored: int = 0
    still_running: int = 0
    filtered_out: int = 0
    requests: int = 0
    rate_limited_until: int | None = None

    @property
    def complete(self) -> bool:
        return self.rate_limited_until is None


def collect(
    client: GitHubClient,
    connection: sqlite3.Connection,
    repo: str,
    max_pages: int = 10,
    per_page: int = 100,
    workflows: set[str] | None = None,
) -> CollectResult:
    """`workflows` keeps only runs whose workflow name or file path is in it."""
    result = CollectResult()
    requests_before = client.requests_made
    try:
        for run in client.workflow_runs(repo, per_page=per_page, max_pages=max_pages):
            if workflows and run["name"] not in workflows and run["path"] not in workflows:
                result.filtered_out += 1
                continue
            if run["status"] != "completed":
                result.still_running += 1
                continue
            for attempt in range(1, run["run_attempt"] + 1):
                if store.has_attempt(connection, repo, run["id"], attempt):
                    result.already_stored += 1
                    continue
                attempt_run = run if attempt == run["run_attempt"] else client.run_attempt(repo, run["id"], attempt)
                jobs = client.attempt_jobs(repo, run["id"], attempt)
                store.save_attempt(connection, repo, attempt_run, jobs)
                result.saved += 1
    except RateLimited as limit:
        result.rate_limited_until = limit.reset_at
    result.requests = client.requests_made - requests_before
    return result
