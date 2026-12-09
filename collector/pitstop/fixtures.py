"""Record real API answers for the tests, and replay them without a network.

Bodies are slimmed to the fields Pitstop reads before they are written, so a
fixture never holds an actor, a commit author or an e-mail address.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .github import Transport, slim_job, slim_run, urllib_transport

KEPT_HEADERS = ("link", "x-ratelimit-remaining", "x-ratelimit-reset")


def scrub_body(url: str, body: bytes) -> dict:
    data = json.loads(body)
    path = url.split("?", 1)[0]
    if path.endswith("/actions/runs"):
        return {"total_count": data.get("total_count"), "workflow_runs": [slim_run(r) for r in data["workflow_runs"]]}
    if path.endswith("/jobs"):
        return {"total_count": data.get("total_count"), "jobs": [slim_job(j) for j in data["jobs"]]}
    if re.search(r"/attempts/\d+$", path):
        return slim_run(data)
    raise ValueError(f"No scrubbing rule for {path}")


class RecordingTransport:
    """Calls the real API and keeps a slimmed copy of every 200 answer."""

    def __init__(self, inner: Transport = urllib_transport) -> None:
        self.inner = inner
        self.recorded: dict[str, dict] = {}

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        status, response_headers, body = self.inner(url, headers)
        if status == 200:
            kept = {k: v for k, v in response_headers.items() if k in KEPT_HEADERS}
            self.recorded[url] = {"headers": kept, "body": scrub_body(url, body)}
        return status, response_headers, body

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.recorded, indent=1, sort_keys=True) + "\n", encoding="utf-8")


class ReplayTransport:
    """Answers from a recorded file; an unknown URL is a test failure, not a network call."""

    def __init__(self, recorded: dict[str, dict]) -> None:
        self.recorded = recorded
        self.calls: list[str] = []

    @classmethod
    def from_file(cls, path: Path) -> ReplayTransport:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def __call__(self, url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
        self.calls.append(url)
        if url not in self.recorded:
            raise AssertionError(f"Not in the fixture: {url}")
        answer = self.recorded[url]
        return 200, answer["headers"], json.dumps(answer["body"]).encode()
