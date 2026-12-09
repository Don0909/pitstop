"""Export the JSON files the dashboard reads, from the database and a config file.

pitstop.toml lists the repositories, the workflow to show for each, the CI
changes worth marking on the timeline, and the what-if scenarios to replay:

    [[repo]]
    name = "Don0909/reservas-excursiones-islandia"
    title = "Iceland Excursions"
    workflow = "CI"
    scenarios = ["scenarios/reservas-path-filters.toml"]

    [[repo.change]]
    at = "2026-12-09T17:56:00Z"
    label = "PR #12: run only the checks that changed"
    url = "https://github.com/Don0909/reservas-excursiones-islandia/pull/12"

Output, under one folder:
    index.json                 one summary per repository
    repos/OWNER--NAME.json     where the time goes, weekly wait, changes, flaky runs
    whatif.json                every scenario replayed
"""

from __future__ import annotations

import json
import re
import sqlite3
import tomllib
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import whatif
from .flaky import flaky_runs
from .metrics import RAN, _labels, percentile, seconds

# A before/after verdict needs this many runs on each side of a change.
MIN_RUNS_TO_JUDGE = 5


def load_config(path: Path) -> dict:
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    repos = config.get("repo", [])
    if not repos:
        raise ValueError(f"{path} lists no [[repo]]")
    for repo in repos:
        for key in ("name", "workflow"):
            if key not in repo:
                raise ValueError(f"A [[repo]] in {path} has no {key}")
    return config


def step_label(name: str) -> str:
    """What a person calls the step: no 'Run ' prefix, cleanup steps grouped."""
    if name.startswith("Post ") or name == "Complete job":
        return "Clean up"
    if name == "Set up job":
        return "Set up"
    name = name.removeprefix("Run ")
    match = re.fullmatch(r"[\w.-]+/([\w.-]+)(?:/[\w./-]+)?@[\w.-]+", name)
    return match.group(1) if match else name


def _stats(values: list[float]) -> dict:
    return {
        "p50": round(percentile(values, 0.5), 1),
        "p90": round(percentile(values, 0.9), 1),
        "max": round(max(values), 1),
        "samples": len(values),
    }


def _workflow_paths(connection: sqlite3.Connection, repo: str, workflow: str) -> list[str]:
    return [path for path, label in _labels(connection, repo).items() if label == workflow]


def _runs(connection: sqlite3.Connection, repo: str, paths: list[str]) -> list[tuple]:
    """Latest attempt of every finished run: (run_id, attempt, event, created_at, wait seconds)."""
    if not paths:
        return []
    rows = connection.execute(
        f"""
        SELECT r.run_id, r.attempt, r.event, r.created_at, r.started_at, r.updated_at
        FROM runs r
        WHERE r.repo = ? AND r.conclusion IN ('success', 'failure')
          AND r.workflow_path IN ({",".join("?" * len(paths))})
          AND r.attempt = (SELECT MAX(attempt) FROM runs x WHERE x.repo = r.repo AND x.run_id = r.run_id)
        ORDER BY r.created_at
        """,
        (repo, *paths),
    ).fetchall()
    return [(run_id, attempt, event, created, seconds(start, end)) for run_id, attempt, event, created, start, end in rows]


def _jobs(connection: sqlite3.Connection, repo: str, runs: list[tuple]) -> list[dict]:
    """Each job with its times and its steps in order, slowest job first."""
    durations: dict[str, list[float]] = {}
    failures: dict[str, int] = {}
    steps: dict[str, dict[str, list[float]]] = {}
    order: dict[str, dict[str, list[int]]] = {}
    for run_id, attempt, *_ in runs:
        for job_id, name, conclusion, start, end in connection.execute(
            "SELECT job_id, name, conclusion, started_at, completed_at FROM jobs WHERE repo = ? AND run_id = ? AND attempt = ?",
            (repo, run_id, attempt),
        ):
            if conclusion not in RAN or (duration := seconds(start, end)) is None:
                continue
            durations.setdefault(name, []).append(duration)
            failures[name] = failures.get(name, 0) + (conclusion == "failure")
            per_run: dict[str, float] = {}
            for number, step, step_start, step_end in connection.execute(
                "SELECT number, name, started_at, completed_at FROM steps WHERE job_id = ? ORDER BY number", (job_id,)
            ):
                label = step_label(step)
                per_run[label] = per_run.get(label, 0) + (seconds(step_start, step_end) or 0)
                order.setdefault(name, {}).setdefault(label, []).append(number)
            for label, value in per_run.items():
                steps.setdefault(name, {}).setdefault(label, []).append(value)
    jobs = []
    for name, values in durations.items():
        step_list = [
            {"name": label, "p50": round(percentile(v, 0.5), 1)}
            for label, v in sorted(steps.get(name, {}).items(), key=lambda kv: min(order[name][kv[0]]))
        ]
        jobs.append({"name": name, **_stats(values), "failures": failures[name], "steps": step_list})
    return sorted(jobs, key=lambda j: j["p50"], reverse=True)


def opportunity(jobs: list[dict]) -> dict | None:
    """The biggest step of the slowest job: where a saving shortens the wait."""
    if not jobs:
        return None
    job = jobs[0]
    candidates = [s for s in job["steps"] if s["name"] not in ("Set up", "Clean up")]
    if not candidates or not job["p50"]:
        return None
    step = max(candidates, key=lambda s: s["p50"])
    return {"job": job["name"], "step": step["name"], "p50": step["p50"], "share": round(step["p50"] / job["p50"], 2)}


def _week(timestamp: str) -> str:
    day = datetime.fromisoformat(timestamp).date()
    return (day - timedelta(days=day.weekday())).isoformat()


def weekly(runs: list[tuple]) -> list[dict]:
    weeks: dict[str, list[float]] = {}
    for *_, created, wait in runs:
        if wait is not None:
            weeks.setdefault(_week(created), []).append(wait)
    return [{"week": week, "p50": round(percentile(v, 0.5), 1), "runs": len(v)} for week, v in sorted(weeks.items())]


def before_after(runs: list[tuple], at: str) -> dict:
    def side(values: list[float]) -> dict | None:
        return {"runs": len(values), "p50": round(percentile(values, 0.5), 1)} if values else None

    before = [wait for *_, created, wait in runs if wait is not None and created < at]
    after = [wait for *_, created, wait in runs if wait is not None and created >= at]
    enough = len(before) >= MIN_RUNS_TO_JUDGE and len(after) >= MIN_RUNS_TO_JUDGE
    return {"before": side(before), "after": side(after), "enough": enough, "min_runs": MIN_RUNS_TO_JUDGE}


def repo_report(connection: sqlite3.Connection, entry: dict) -> dict:
    repo, workflow = entry["name"], entry["workflow"]
    runs = _runs(connection, repo, _workflow_paths(connection, repo, workflow))
    waits = [wait for *_, wait in runs if wait is not None]
    jobs = _jobs(connection, repo, runs)
    flaky = [
        asdict(f) | {"url": f"https://github.com/{repo}/actions/runs/{f.failed_run}/attempts/{f.failed_attempt}"}
        for f in flaky_runs(connection, repo)
        if f.workflow == workflow
    ]
    changes = [
        {"at": c["at"], "label": c["label"], "url": c.get("url")} | before_after(runs, c["at"])
        for c in entry.get("change", [])
    ]
    return {
        "name": repo,
        "title": entry.get("title", repo.split("/")[-1]),
        "workflow": workflow,
        "runs": len(runs),
        "from": runs[0][3] if runs else None,
        "to": runs[-1][3] if runs else None,
        "wait": _stats(waits) if waits else None,
        "jobs": jobs,
        "opportunity": opportunity(jobs),
        "weekly": weekly(runs),
        "changes": changes,
        "flaky": flaky,
    }


def repo_file(name: str) -> str:
    return name.replace("/", "--") + ".json"


def export(connection: sqlite3.Connection, config: dict, config_dir: Path, clones: Path | None, out: Path) -> dict:
    (out / "repos").mkdir(parents=True, exist_ok=True)
    summaries, scenarios = [], []
    for entry in config["repo"]:
        report = repo_report(connection, entry)
        (out / "repos" / repo_file(entry["name"])).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        summaries.append({
            "name": report["name"],
            "title": report["title"],
            "file": f"repos/{repo_file(entry['name'])}",
            "runs": report["runs"],
            "last_run": report["to"],
            "wait": report["wait"],
            "flaky": len(report["flaky"]),
            "weekly": report["weekly"],
            "opportunity": report["opportunity"],
        })
        for scenario_path in entry.get("scenarios", []):
            path = config_dir / scenario_path
            scenario = whatif.load_scenario(path)
            clone = _clone_for(clones, entry["name"])
            if clone is None:
                continue
            result = whatif.replay(connection, entry["name"], scenario, clone)
            scenarios.append({
                "repo": entry["name"],
                "rules": path.read_text(encoding="utf-8"),
                **result.summary(),
                "jobs": sorted({j.name for r in result.runs for j in r.jobs}),
                "runs_detail": [
                    {"run_id": r.run_id, "head_sha": r.head_sha, "title": r.title,
                     "jobs": [{"name": j.name, "before": j.before, "after": j.after} for j in r.jobs]}
                    for r in result.runs
                ],
            })
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index = {"generated_at": generated, "repos": summaries}
    (out / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")
    (out / "whatif.json").write_text(json.dumps(scenarios, indent=1) + "\n", encoding="utf-8")
    return {"repos": len(summaries), "scenarios": len(scenarios)}


def _clone_for(clones: Path | None, repo: str) -> Path | None:
    if clones is None:
        return None
    short = repo.split("/")[-1]
    for candidate in (clones / short, clones / f"{short}.git"):
        if candidate.exists():
            return candidate
    return None
