"""Read-only client for the GitHub Actions REST API, standard library only.

Only the fields Pitstop needs leave this module: no actor, no commit author,
no e-mail addresses. What is not kept cannot leak into the database, the
fixtures or the published dashboard.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

API = "https://api.github.com"

# (url, headers) -> (status, response headers, body)
Transport = Callable[[str, dict[str, str]], tuple[int, dict[str, str], bytes]]

RUN_FIELDS = (
    "id",
    "name",
    "path",
    "event",
    "head_branch",
    "head_sha",
    "display_title",
    "status",
    "conclusion",
    "run_attempt",
    "created_at",
    "run_started_at",
    "updated_at",
)
JOB_FIELDS = ("id", "run_id", "run_attempt", "name", "status", "conclusion", "started_at", "completed_at")
STEP_FIELDS = ("number", "name", "status", "conclusion", "started_at", "completed_at")


class GitHubError(Exception):
    """The API answered with an error."""


class RateLimited(GitHubError):
    """No requests left until `reset_at` (Unix time)."""

    def __init__(self, reset_at: int | None) -> None:
        super().__init__(f"GitHub API rate limit reached; resets at {reset_at}")
        self.reset_at = reset_at


def urllib_transport(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read()
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read()


def slim_run(run: dict) -> dict:
    return {key: run.get(key) for key in RUN_FIELDS}


def slim_job(job: dict) -> dict:
    slim = {key: job.get(key) for key in JOB_FIELDS}
    slim["steps"] = [{key: step.get(key) for key in STEP_FIELDS} for step in job.get("steps") or []]
    return slim


def _next_link(link_header: str | None) -> str | None:
    if not link_header:
        return None
    match = re.search(r'<([^>]+)>;\s*rel="next"', link_header)
    return match.group(1) if match else None


@dataclass
class GitHubClient:
    token: str | None = None
    transport: Transport = urllib_transport
    api: str = API
    requests_made: int = field(default=0, init=False)

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "pitstop-ci-analyzer",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _get(self, url: str) -> tuple[dict, str | None]:
        self.requests_made += 1
        status, headers, body = self.transport(url, self._headers())
        if status in (403, 429) and headers.get("x-ratelimit-remaining") == "0":
            reset = headers.get("x-ratelimit-reset")
            raise RateLimited(int(reset) if reset else None)
        if status != 200:
            raise GitHubError(f"GET {url} answered {status}: {body[:200]!r}")
        return json.loads(body), _next_link(headers.get("link"))

    def _url(self, path: str, params: dict[str, object] | None = None) -> str:
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        return f"{self.api}{path}{query}"

    def workflow_runs(self, repo: str, per_page: int = 100, max_pages: int = 10) -> Iterator[dict]:
        """Runs of every workflow in `repo`, newest first, latest attempt of each."""
        url: str | None = self._url(f"/repos/{repo}/actions/runs", {"per_page": per_page})
        pages = 0
        while url and pages < max_pages:
            data, url = self._get(url)
            pages += 1
            for run in data.get("workflow_runs", []):
                yield slim_run(run)

    def run_attempt(self, repo: str, run_id: int, attempt: int) -> dict:
        data, _ = self._get(self._url(f"/repos/{repo}/actions/runs/{run_id}/attempts/{attempt}"))
        return slim_run(data)

    def attempt_jobs(self, repo: str, run_id: int, attempt: int) -> list[dict]:
        url: str | None = self._url(
            f"/repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs", {"per_page": 100}
        )
        jobs: list[dict] = []
        while url:
            data, url = self._get(url)
            jobs.extend(slim_job(job) for job in data.get("jobs", []))
        return jobs
