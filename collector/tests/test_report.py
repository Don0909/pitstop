import json
import unittest
from pathlib import Path

from pitstop import store
from pitstop.collect import collect
from pitstop.fixtures import ReplayTransport
from pitstop.github import GitHubClient
from pitstop.report import build_report, format_text

FIXTURE = Path(__file__).parent / "fixtures" / "reservas-6-runs.json"
REPO = "Don0909/reservas-excursiones-islandia"


class RecordedReportTest(unittest.TestCase):
    """The report on real runs recorded from GitHub."""

    @classmethod
    def setUpClass(cls):
        cls.db = store.connect(":memory:")
        client = GitHubClient(transport=ReplayTransport.from_file(FIXTURE))
        collect(client, cls.db, REPO, max_pages=1, per_page=6)
        cls.report = build_report(cls.db, REPO, top_steps=5)

    def test_guide_app_is_the_slowest_ci_job(self):
        ci_jobs = [j for j in self.report["jobs"] if j["workflow"] == "CI"]
        self.assertEqual(ci_jobs[0]["job"], "Guide app")
        self.assertEqual(ci_jobs[-1]["job"], "Detect changes")

    def test_lists_the_slowest_steps_with_their_share(self):
        steps = self.report["slowest_steps"]
        self.assertEqual(len(steps), 5)
        self.assertTrue(all(0 < s["share_of_job"] <= 1 for s in steps))

    def test_is_json_ready(self):
        decoded = json.loads(json.dumps(self.report))
        self.assertEqual(decoded["attempts"], 6)
        self.assertEqual(decoded["flaky_runs"], [])

    def test_text_names_every_section(self):
        text = format_text(self.report)
        for heading in ("Workflows (wall time)", "Jobs", "Slowest steps", "Flaky runs: none found"):
            self.assertIn(heading, text)


class EmptyReportTest(unittest.TestCase):
    def test_a_repository_with_no_runs(self):
        report = build_report(store.connect(":memory:"), "o/empty")
        self.assertEqual((report["attempts"], report["jobs"]), (0, []))
        self.assertIn("o/empty: 0 run attempts", format_text(report))


if __name__ == "__main__":
    unittest.main()
