"""What if: replay a CI change over the runs already stored, before shipping it.

A scenario is a TOML file with two kinds of rule:

    extra_job_seconds = 7          # a new job every run waits for, such as a change detector
    before = "2026-12-09T17:56:00Z"  # optional: replay only runs created earlier

    [[only_if_changed]]            # run this job only when these paths change
    workflow = "CI"
    job = "Guide app"
    paths = ["mobile/**", "web/src/**", ".github/workflows/ci.yml"]

    [[speed_up_step]]              # this step keeps only part of its time, such as with a cache
    workflow = "CI"
    job = "End-to-end"
    step = "Run npx playwright install --with-deps chromium"
    keep = 0.25

The changed files of each run come from a local clone (`git diff` against the
first parent), so a replay costs no API requests. Only push runs are replayed:
for them that diff is exactly what the push changed.
"""

from __future__ import annotations

import re
import sqlite3
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .metrics import RAN, _labels, seconds


@dataclass
class OnlyIfChanged:
    workflow: str
    job: str
    paths: list[str]


@dataclass
class SpeedUpStep:
    workflow: str
    job: str
    step: str
    keep: float


@dataclass
class Scenario:
    name: str
    only_if_changed: list[OnlyIfChanged] = field(default_factory=list)
    speed_up_step: list[SpeedUpStep] = field(default_factory=list)
    extra_job_seconds: float = 0
    before: str | None = None

    @property
    def workflows(self) -> set[str]:
        return {r.workflow for r in self.only_if_changed} | {r.workflow for r in self.speed_up_step}


def load_scenario(path: Path) -> Scenario:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    scenario = Scenario(
        name=data.get("name", path.stem),
        only_if_changed=[OnlyIfChanged(**rule) for rule in data.get("only_if_changed", [])],
        speed_up_step=[SpeedUpStep(**rule) for rule in data.get("speed_up_step", [])],
        extra_job_seconds=float(data.get("extra_job_seconds", 0)),
        before=data.get("before"),
    )
    for rule in scenario.speed_up_step:
        if not 0 <= rule.keep <= 1:
            raise ValueError(f"keep must be between 0 and 1, not {rule.keep} ({rule.step})")
    if not scenario.workflows:
        raise ValueError(f"{path} has no rules")
    return scenario


def glob_regex(pattern: str) -> re.Pattern:
    """`**` crosses folders, `*` and `?` stay inside one, as in GitHub's path filters."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def matches(files: list[str], patterns: list[str]) -> bool:
    regexes = [glob_regex(p) for p in patterns]
    return any(r.match(f) for f in files for r in regexes)


def changed_files(git_dir: Path, sha: str) -> list[str] | None:
    """Files the commit changed against its first parent; None if the clone lacks it."""
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(git_dir), *args], capture_output=True, text=True)

    if git("cat-file", "-e", f"{sha}^{{commit}}").returncode != 0:
        return None
    parent = git("rev-parse", "--verify", "--quiet", f"{sha}^1")
    if parent.returncode != 0:  # the first commit: everything in it is new
        listing = git("show", "--name-only", "--format=", sha)
    else:
        listing = git("diff", "--name-only", f"{sha}^1", sha)
    return [line for line in listing.stdout.splitlines() if line]


@dataclass
class JobReplay:
    name: str
    before: float
    after: float  # 0 when the rule skips it


@dataclass
class RunReplay:
    run_id: int
    head_sha: str
    title: str | None
    jobs: list[JobReplay]
    extra: float

    @property
    def job_seconds_before(self) -> float:
        return sum(j.before for j in self.jobs)

    @property
    def job_seconds_after(self) -> float:
        return sum(j.after for j in self.jobs) + self.extra

    @property
    def wait_before(self) -> float:
        """Jobs run side by side: the run is as long as its longest job."""
        return max((j.before for j in self.jobs), default=0)

    @property
    def wait_after(self) -> float:
        return self.extra + max((j.after for j in self.jobs), default=0)


@dataclass
class ReplayResult:
    scenario: str
    runs: list[RunReplay]
    missing_commits: list[str]

    def total(self, attribute: str) -> float:
        return round(sum(getattr(r, attribute) for r in self.runs), 1)

    def summary(self) -> dict:
        before, after = self.total("job_seconds_before"), self.total("job_seconds_after")
        wait_before, wait_after = self.total("wait_before"), self.total("wait_after")
        return {
            "scenario": self.scenario,
            "runs": len(self.runs),
            "runs_with_no_jobs": sum(1 for r in self.runs if all(j.after == 0 for j in r.jobs)),
            "missing_commits": len(self.missing_commits),
            "job_seconds_before": before,
            "job_seconds_after": after,
            "job_seconds_saved_pct": round(100 * (before - after) / before, 1) if before else 0,
            "wait_seconds_before": wait_before,
            "wait_seconds_after": wait_after,
            "wait_saved_pct": round(100 * (wait_before - wait_after) / wait_before, 1) if wait_before else 0,
        }


def replay(connection: sqlite3.Connection, repo: str, scenario: Scenario, git_dir: Path) -> ReplayResult:
    labels = _labels(connection, repo)
    paths = [p for p, label in labels.items() if label in scenario.workflows]
    if not paths:
        raise ValueError(f"No stored runs of {sorted(scenario.workflows)} in {repo}")
    runs = connection.execute(
        f"""
        SELECT r.workflow_path, r.run_id, r.attempt, r.head_sha, r.title
        FROM runs r
        WHERE r.repo = ? AND r.event = 'push' AND r.conclusion IN ('success', 'failure')
          AND r.workflow_path IN ({",".join("?" * len(paths))})
          AND r.attempt = (SELECT MAX(attempt) FROM runs x WHERE x.repo = r.repo AND x.run_id = r.run_id)
          AND r.created_at < ?
        ORDER BY r.created_at
        """,
        (repo, *paths, scenario.before or "9999"),
    ).fetchall()

    replays, missing = [], []
    for path, run_id, attempt, sha, title in runs:
        files = changed_files(git_dir, sha)
        if files is None:
            missing.append(sha)
            continue
        workflow = labels[path]
        job_rows = connection.execute(
            "SELECT job_id, name, conclusion, started_at, completed_at FROM jobs WHERE repo = ? AND run_id = ? AND attempt = ?",
            (repo, run_id, attempt),
        ).fetchall()
        jobs = []
        for job_id, name, conclusion, start, end in job_rows:
            if conclusion not in RAN or (duration := seconds(start, end)) is None:
                continue
            after = duration
            for rule in scenario.only_if_changed:
                if rule.workflow == workflow and rule.job == name and not matches(files, rule.paths):
                    after = 0
            if after:
                for rule in scenario.speed_up_step:
                    if rule.workflow == workflow and rule.job == name:
                        for step_start, step_end in connection.execute(
                            "SELECT started_at, completed_at FROM steps WHERE job_id = ? AND name = ? AND conclusion = 'success'",
                            (job_id, rule.step),
                        ):
                            after -= (seconds(step_start, step_end) or 0) * (1 - rule.keep)
            jobs.append(JobReplay(name, duration, round(after, 1)))
        replays.append(RunReplay(run_id, sha, title, jobs, scenario.extra_job_seconds))
    return ReplayResult(scenario.name, replays, missing)


def format_text(result: ReplayResult) -> str:
    s = result.summary()
    lines = [
        f"What if: {s['scenario']}",
        f"{s['runs']} push runs replayed ({s['missing_commits']} skipped: commit not in the local clone)",
        f"Runner time: {s['job_seconds_before']:.0f} s -> {s['job_seconds_after']:.0f} s ({s['job_seconds_saved_pct']}% less)",
        f"Waiting time: {s['wait_seconds_before']:.0f} s -> {s['wait_seconds_after']:.0f} s ({s['wait_saved_pct']}% less)",
        f"Runs where every job is skipped: {s['runs_with_no_jobs']}",
    ]
    return "\n".join(lines) + "\n"
