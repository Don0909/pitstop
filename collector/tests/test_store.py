import sqlite3
import tempfile
import unittest
from pathlib import Path

from pitstop import store


def run(attempt: int = 1, conclusion: str = "success") -> dict:
    return {
        "id": 1, "name": "CI", "path": ".github/workflows/ci.yml", "event": "push", "head_branch": "main",
        "head_sha": "abc", "display_title": "Fix", "status": "completed", "conclusion": conclusion,
        "run_attempt": attempt, "created_at": "2026-12-01T10:00:00Z", "run_started_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-01T10:01:00Z",
    }


def job(job_id: int = 7) -> dict:
    return {"id": job_id, "name": "Web", "conclusion": "success", "started_at": "a", "completed_at": "b",
            "steps": [{"number": 1, "name": "Set up job", "conclusion": "success", "started_at": "a",
                       "completed_at": "b"}]}


class MigrationTest(unittest.TestCase):
    def test_reopening_a_database_does_not_migrate_twice(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pitstop.sqlite"
            store.connect(path).close()
            connection = store.connect(path)
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, len(store.MIGRATIONS))
            connection.close()


class SaveTest(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(":memory:")

    def test_saving_twice_keeps_one_copy(self):
        store.save_attempt(self.db, "o/r", run(), [job()])
        store.save_attempt(self.db, "o/r", run(), [job()])
        counts = [self.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("runs", "jobs", "steps")]
        self.assertEqual(counts, [1, 1, 1])

    def test_attempts_are_separate_rows(self):
        store.save_attempt(self.db, "o/r", run(1, "failure"), [job(7)])
        store.save_attempt(self.db, "o/r", run(2, "success"), [job(8)])
        self.assertTrue(store.has_attempt(self.db, "o/r", 1, 1))
        self.assertTrue(store.has_attempt(self.db, "o/r", 1, 2))
        self.assertFalse(store.has_attempt(self.db, "o/r", 1, 3))

    def test_a_job_needs_its_run(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.db:
                self.db.execute(
                    "INSERT INTO jobs (job_id, repo, run_id, attempt, name) VALUES (1, 'o/r', 99, 1, 'Web')"
                )


if __name__ == "__main__":
    unittest.main()
