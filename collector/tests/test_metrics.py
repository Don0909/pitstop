import unittest

from pitstop import store
from pitstop.metrics import job_timings, percentile, run_timings, seconds, step_timings, workflow_label

from .helpers import save


class PercentileTest(unittest.TestCase):
    def test_interpolates_between_ranks(self):
        self.assertEqual(percentile([10, 20, 30, 40], 0.5), 25)
        self.assertAlmostEqual(percentile([10, 20, 30, 40], 0.9), 37)

    def test_one_value_is_every_percentile(self):
        self.assertEqual(percentile([7], 0.9), 7)

    def test_needs_values(self):
        with self.assertRaises(ValueError):
            percentile([], 0.5)

    def test_seconds_between_github_timestamps(self):
        self.assertEqual(seconds("2026-12-09T17:56:23Z", "2026-12-09T17:57:41Z"), 78)
        self.assertIsNone(seconds(None, "2026-12-09T17:57:41Z"))


class LabelTest(unittest.TestCase):
    def test_github_workflows_are_named_by_path(self):
        self.assertEqual(workflow_label("PR #12", "dynamic/github-code-scanning/codeql"), "github-code-scanning/codeql")
        self.assertEqual(workflow_label("CI", ".github/workflows/ci.yml"), "CI")


class TimingTest(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(":memory:")
        for i, guide in enumerate([60, 70, 80, 90, 200]):
            save(self.db, run_id=i + 1, start=i * 1000, wall=guide + 5, jobs=(
                ("Web", "success", 30, (("npm ci", "success", 10), ("npm test", "success", 20))),
                ("Guide app", "success", guide, (("build", "success", guide - 10),)),
            ))

    def test_jobs_sorted_by_typical_time(self):
        jobs = job_timings(self.db, "o/r")
        self.assertEqual([j.job for j in jobs], ["Guide app", "Web"])
        guide = jobs[0]
        self.assertEqual((guide.samples, guide.p50, guide.max), (5, 80, 200))
        self.assertAlmostEqual(guide.p90, 156)

    def test_skipped_and_cancelled_jobs_do_not_count(self):
        save(self.db, run_id=9, start=9000, jobs=(("Guide app", "skipped", 0, ()), ("Web", "cancelled", 1, ())))
        guide = next(j for j in job_timings(self.db, "o/r") if j.job == "Guide app")
        self.assertEqual(guide.samples, 5)

    def test_failures_are_counted(self):
        save(self.db, run_id=9, start=9000, conclusion="failure", jobs=(("Web", "failure", 30, ()),))
        web = next(j for j in job_timings(self.db, "o/r") if j.job == "Web")
        self.assertEqual((web.samples, web.failures), (6, 1))

    def test_steps_know_their_share_of_the_job(self):
        steps = step_timings(self.db, "o/r", top=2)
        self.assertEqual([s.step for s in steps], ["build", "npm test"])
        self.assertEqual(steps[0].share_of_job, round(70 / 80, 2))

    def test_runs_are_timed_per_workflow(self):
        save(self.db, run_id=20, start=20000, wall=30, workflow="Deploy demo", path=".github/workflows/pages.yml")
        names = [w.workflow for w in run_timings(self.db, "o/r")]
        self.assertEqual(names, ["CI", "Deploy demo"])

    def test_dynamic_workflows_with_changing_names_are_one_group(self):
        for i, name in enumerate(["PR #1", "PR #2", "Push on main"]):
            save(self.db, run_id=30 + i, start=30000 + i, workflow=name, path="dynamic/github-code-scanning/codeql")
        codeql = [w for w in run_timings(self.db, "o/r") if w.workflow == "github-code-scanning/codeql"]
        self.assertEqual(len(codeql), 1)
        self.assertEqual(codeql[0].samples, 3)


if __name__ == "__main__":
    unittest.main()
