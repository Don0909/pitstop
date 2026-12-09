import unittest

from pitstop import store
from pitstop.flaky import flaky_jobs, flaky_runs

from .helpers import save

FAILED = (("Web", "success", 30, ()), ("E2E", "failure", 90, ()))
PASSED = (("Web", "success", 30, ()), ("E2E", "success", 95, ()))


class FlakyTest(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(":memory:")

    def test_a_failure_fixed_by_re_running(self):
        save(self.db, run_id=1, attempt=1, conclusion="failure", jobs=FAILED)
        save(self.db, run_id=1, attempt=2, start=300, jobs=PASSED)
        [found] = flaky_runs(self.db, "o/r")
        self.assertEqual((found.kind, found.jobs), ("re-run", ["E2E"]))
        self.assertEqual((found.failed_attempt, found.passed_attempt), (1, 2))

    def test_another_run_of_the_same_commit_passes(self):
        save(self.db, run_id=1, conclusion="failure", jobs=FAILED)
        save(self.db, run_id=2, start=600, jobs=PASSED)
        [found] = flaky_runs(self.db, "o/r")
        self.assertEqual((found.kind, found.failed_run, found.passed_run), ("same commit", 1, 2))

    def test_a_new_commit_that_passes_is_a_fix(self):
        save(self.db, run_id=1, sha="abc", conclusion="failure", jobs=FAILED)
        save(self.db, run_id=2, sha="def", start=600, jobs=PASSED)
        self.assertEqual(flaky_runs(self.db, "o/r"), [])

    def test_push_and_pull_request_are_not_compared(self):
        save(self.db, run_id=1, event="pull_request", conclusion="failure", jobs=FAILED)
        save(self.db, run_id=2, event="push", start=600, jobs=PASSED)
        self.assertEqual(flaky_runs(self.db, "o/r"), [])

    def test_failing_twice_is_not_flaky(self):
        save(self.db, run_id=1, attempt=1, conclusion="failure", jobs=FAILED)
        save(self.db, run_id=1, attempt=2, start=300, conclusion="failure", jobs=FAILED)
        self.assertEqual(flaky_runs(self.db, "o/r"), [])

    def test_counts_flaky_runs_per_job(self):
        save(self.db, run_id=1, attempt=1, conclusion="failure", jobs=FAILED)
        save(self.db, run_id=1, attempt=2, start=300, jobs=PASSED)
        save(self.db, run_id=5, sha="def", start=900, conclusion="failure", jobs=FAILED)
        save(self.db, run_id=6, sha="def", start=1200, jobs=PASSED)
        self.assertEqual(flaky_jobs(flaky_runs(self.db, "o/r")), [("CI", "E2E", 2)])


if __name__ == "__main__":
    unittest.main()
