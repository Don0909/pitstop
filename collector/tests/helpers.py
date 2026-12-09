"""Build small histories in an in-memory database, with times in seconds."""

from datetime import datetime, timedelta, timezone

from pitstop import store

T0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def at(second: float) -> str:
    return (T0 + timedelta(seconds=second)).strftime("%Y-%m-%dT%H:%M:%SZ")


def save(db, *, run_id, attempt=1, sha="abc", event="push", conclusion="success", start=0, wall=60,
         workflow="CI", path=".github/workflows/ci.yml", jobs=(("Web", "success", 50, ()),), repo="o/r"):
    """jobs: (name, conclusion, seconds, steps), steps: (name, conclusion, seconds)."""
    run = {
        "id": run_id, "name": workflow, "path": path, "event": event, "head_branch": "main", "head_sha": sha,
        "display_title": "x", "status": "completed", "conclusion": conclusion, "run_attempt": attempt,
        "created_at": at(start), "run_started_at": at(start), "updated_at": at(start + wall),
    }
    saved_jobs = []
    for index, (name, job_conclusion, duration, steps) in enumerate(jobs):
        step_rows, offset = [], start + 1
        for number, (step_name, step_conclusion, step_seconds) in enumerate(steps, start=1):
            step_rows.append({"number": number, "name": step_name, "conclusion": step_conclusion,
                              "started_at": at(offset), "completed_at": at(offset + step_seconds)})
            offset += step_seconds
        saved_jobs.append({"id": run_id * 100 + attempt * 10 + index, "name": name, "conclusion": job_conclusion,
                           "started_at": at(start + 1), "completed_at": at(start + 1 + duration), "steps": step_rows})
    store.save_attempt(db, repo, run, saved_jobs)
