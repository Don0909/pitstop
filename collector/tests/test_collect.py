import json
import sqlite3
import unittest
from pathlib import Path

from pitstop import store
from pitstop.collect import collect
from pitstop.fixtures import ReplayTransport, scrub_body
from pitstop.github import GitHubClient

FIXTURE = Path(__file__).parent / "fixtures" / "reservas-6-runs.json"
REPO = "Don0909/reservas-excursiones-islandia"
API = "https://api.github.com"


def fresh_db() -> sqlite3.Connection:
    return store.connect(":memory:")


class RecordedFixtureTest(unittest.TestCase):
    """Real answers from GitHub, recorded with `python3 -m pitstop record`."""

    def setUp(self):
        self.transport = ReplayTransport.from_file(FIXTURE)
        self.client = GitHubClient(transport=self.transport)
        self.db = fresh_db()

    def test_fixture_holds_no_personal_data(self):
        text = FIXTURE.read_text(encoding="utf-8").lower()
        for word in ('"actor"', '"author"', "email", "avatar", '"login"'):
            self.assertNotIn(word, text)

    def test_stores_every_run_with_its_jobs_and_steps(self):
        result = collect(self.client, self.db, REPO, max_pages=1, per_page=6)
        self.assertTrue(result.complete)
        self.assertEqual(result.saved, 6)
        jobs = self.db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        steps = self.db.execute("SELECT COUNT(*) FROM steps").fetchone()[0]
        self.assertGreater(jobs, 6)
        self.assertGreater(steps, jobs)

    def test_second_collection_only_lists_runs(self):
        collect(self.client, self.db, REPO, max_pages=1, per_page=6)
        calls_before = len(self.transport.calls)
        result = collect(self.client, self.db, REPO, max_pages=1, per_page=6)
        self.assertEqual(result.saved, 0)
        self.assertEqual(result.already_stored, 6)
        self.assertEqual(len(self.transport.calls) - calls_before, 1)

    def test_step_times_are_kept(self):
        collect(self.client, self.db, REPO, max_pages=1, per_page=6)
        row = self.db.execute(
            "SELECT COUNT(*) FROM steps WHERE started_at IS NOT NULL AND completed_at IS NOT NULL"
        ).fetchone()[0]
        self.assertGreater(row, 0)


def run_body(run_id: int, attempt: int, conclusion: str, status: str = "completed") -> dict:
    return {
        "id": run_id, "name": "CI", "path": ".github/workflows/ci.yml", "event": "pull_request",
        "head_branch": "feature", "head_sha": "abc", "display_title": "Feature", "status": status,
        "conclusion": conclusion, "run_attempt": attempt, "created_at": "2026-12-01T10:00:00Z",
        "run_started_at": "2026-12-01T10:00:00Z", "updated_at": "2026-12-01T10:05:00Z",
    }


def jobs_body(job_id: int, run_id: int, attempt: int, conclusion: str) -> dict:
    return {"total_count": 1, "jobs": [{
        "id": job_id, "run_id": run_id, "run_attempt": attempt, "name": "Web", "status": "completed",
        "conclusion": conclusion, "started_at": "2026-12-01T10:00:10Z", "completed_at": "2026-12-01T10:01:00Z",
        "steps": [{"number": 1, "name": "Run npm test", "status": "completed", "conclusion": conclusion,
                   "started_at": "2026-12-01T10:00:20Z", "completed_at": "2026-12-01T10:00:50Z"}],
    }]}


class ReRunTest(unittest.TestCase):
    """A failure fixed by re-running: both attempts must be stored."""

    def make_client(self, runs: list[dict], extra: dict) -> tuple[GitHubClient, ReplayTransport]:
        recorded = {f"{API}/repos/o/r/actions/runs?per_page=100": {"headers": {}, "body": {"workflow_runs": runs}}}
        recorded.update({url: {"headers": {}, "body": body} for url, body in extra.items()})
        transport = ReplayTransport(recorded)
        return GitHubClient(transport=transport), transport

    def test_keeps_the_failed_first_attempt(self):
        base = f"{API}/repos/o/r/actions/runs/10"
        client, _ = self.make_client([run_body(10, 2, "success")], {
            f"{base}/attempts/1": run_body(10, 1, "failure"),
            f"{base}/attempts/1/jobs?per_page=100": jobs_body(100, 10, 1, "failure"),
            f"{base}/attempts/2/jobs?per_page=100": jobs_body(101, 10, 2, "success"),
        })
        db = fresh_db()
        result = collect(client, db, "o/r")
        self.assertEqual(result.saved, 2)
        rows = db.execute("SELECT attempt, conclusion FROM runs ORDER BY attempt").fetchall()
        self.assertEqual(rows, [(1, "failure"), (2, "success")])

    def test_skips_runs_still_in_progress(self):
        client, _ = self.make_client([run_body(11, 1, None, status="in_progress")], {})
        db = fresh_db()
        result = collect(client, db, "o/r")
        self.assertEqual((result.saved, result.still_running), (0, 1))

    def test_rate_limit_keeps_what_was_saved(self):
        base = f"{API}/repos/o/r/actions/runs"
        recorded = {
            f"{base}?per_page=100": {"headers": {}, "body": {"workflow_runs": [run_body(12, 1, "success"),
                                                                               run_body(13, 1, "success")]}},
            f"{base}/12/attempts/1/jobs?per_page=100": {"headers": {}, "body": jobs_body(120, 12, 1, "success")},
        }

        def transport(url, headers):
            if url == f"{base}/13/attempts/1/jobs?per_page=100":
                return 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "99"}, b"{}"
            return 200, recorded[url]["headers"], json.dumps(recorded[url]["body"]).encode()

        db = fresh_db()
        result = collect(GitHubClient(transport=transport), db, "o/r")
        self.assertFalse(result.complete)
        self.assertEqual(result.rate_limited_until, 99)
        self.assertEqual(db.execute("SELECT run_id FROM runs").fetchall(), [(12,)])


class ScrubTest(unittest.TestCase):
    def test_unknown_endpoints_are_refused(self):
        with self.assertRaises(ValueError):
            scrub_body(f"{API}/user", b"{}")


if __name__ == "__main__":
    unittest.main()


class WorkflowFilterTest(unittest.TestCase):
    def test_other_workflows_cost_no_requests(self):
        transport = ReplayTransport.from_file(FIXTURE)
        db = fresh_db()
        result = collect(GitHubClient(transport=transport), db, REPO, max_pages=1, per_page=6, workflows={"CI"})
        self.assertEqual((result.saved, result.filtered_out), (2, 4))
        self.assertEqual(len(transport.calls), 3)
        self.assertEqual({w for (w,) in db.execute("SELECT DISTINCT workflow FROM runs")}, {"CI"})
