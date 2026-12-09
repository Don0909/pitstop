import json
import tempfile
import unittest
from pathlib import Path

from pitstop import store
from pitstop.export import before_after, export, load_config, opportunity, repo_report, step_label, weekly

from .helpers import save

STEPS = (("Set up job", "success", 4), ("Run npm ci", "success", 20), ("Run npm run build", "success", 30),
         ("Post Run actions/checkout@v5", "success", 1), ("Complete job", "success", 1))
JOBS = (("Web", "success", 56, STEPS), ("API", "success", 20, (("Run npm test", "success", 18),)))


class LabelTest(unittest.TestCase):
    def test_steps_get_the_names_people_use(self):
        self.assertEqual(step_label("Run npm run build:web"), "npm run build:web")
        self.assertEqual(step_label("Set up job"), "Set up")
        self.assertEqual(step_label("Post Run actions/setup-node@v5"), "Clean up")
        self.assertEqual(step_label("Complete job"), "Clean up")
        self.assertEqual(step_label("Run actions/checkout@v5"), "checkout")
        self.assertEqual(step_label("dorny/paths-filter@ceb8a2b8f2d89434be7ff52d3de7ec3738c5cc9d"), "paths-filter")
        self.assertEqual(step_label("github/codeql-action/init@v3"), "codeql-action")
        self.assertEqual(step_label("Generated data matches the committed hashes"),
                         "Generated data matches the committed hashes")


class PiecesTest(unittest.TestCase):
    def test_opportunity_is_the_biggest_real_step_of_the_slowest_job(self):
        jobs = [{"name": "Web", "p50": 56, "steps": [{"name": "Set up", "p50": 40}, {"name": "npm run build", "p50": 30},
                                                      {"name": "npm ci", "p50": 20}]}]
        self.assertEqual(opportunity(jobs), {"job": "Web", "step": "npm run build", "p50": 30, "share": 0.54})
        self.assertIsNone(opportunity([]))

    def test_weekly_groups_by_monday(self):
        runs = [(1, 1, "push", "2026-12-08T10:00:00Z", 80), (2, 1, "push", "2026-12-13T10:00:00Z", 60),
                (3, 1, "push", "2026-12-15T10:00:00Z", 10)]
        self.assertEqual(weekly(runs), [{"week": "2026-12-07", "p50": 70.0, "runs": 2},
                                        {"week": "2026-12-14", "p50": 10.0, "runs": 1}])

    def test_before_and_after_a_change(self):
        runs = [(1, 1, "push", "2026-12-01T10:00:00Z", 80), (2, 1, "push", "2026-12-10T10:00:00Z", 10)]
        result = before_after(runs, "2026-12-09T17:56:00Z")
        self.assertEqual(result["before"], {"runs": 1, "p50": 80.0})
        self.assertEqual(result["after"], {"runs": 1, "p50": 10.0})
        self.assertFalse(result["enough"])
        self.assertIsNone(before_after(runs, "2030-01-01T00:00:00Z")["after"])

    def test_a_verdict_needs_five_runs_on_each_side(self):
        runs = [(i, 1, "push", f"2026-12-0{1 if i < 5 else 9}T1{i}:00:00Z", 50) for i in range(10)]
        self.assertTrue(before_after(runs, "2026-12-05T00:00:00Z")["enough"])


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(":memory:")
        for i in range(3):
            save(self.db, run_id=i + 1, start=i * 86400, wall=70 + i, jobs=JOBS)
        save(self.db, run_id=9, start=500, wall=30, workflow="Deploy", path=".github/workflows/pages.yml")

    def test_repository_report(self):
        report = repo_report(self.db, {"name": "o/r", "workflow": "CI"})
        self.assertEqual(report["runs"], 3)
        self.assertEqual(report["wait"]["p50"], 71)
        web = report["jobs"][0]
        self.assertEqual(web["name"], "Web")
        self.assertEqual([s["name"] for s in web["steps"]], ["Set up", "npm ci", "npm run build", "Clean up"])
        self.assertEqual(web["steps"][-1]["p50"], 2)  # both cleanup steps together
        self.assertEqual(report["opportunity"]["step"], "npm run build")

    def test_export_writes_every_file(self):
        out = Path(tempfile.mkdtemp())
        config = {"repo": [{"name": "o/r", "title": "Test", "workflow": "CI",
                            "change": [{"at": "2026-12-02T00:00:00Z", "label": "A change"}]}]}
        counts = export(self.db, config, out, None, out)
        self.assertEqual(counts, {"repos": 1, "scenarios": 0})
        index = json.loads((out / "index.json").read_text())
        self.assertEqual(index["repos"][0]["file"], "repos/o--r.json")
        repo = json.loads((out / "repos" / "o--r.json").read_text())
        self.assertEqual(repo["changes"][0]["before"]["runs"], 1)  # 1 Dec; 2 and 3 Dec come after
        self.assertEqual(json.loads((out / "whatif.json").read_text()), [])

    def test_config_needs_a_workflow(self):
        path = Path(tempfile.mkdtemp()) / "pitstop.toml"
        path.write_text('[[repo]]\nname = "o/r"\n', encoding="utf-8")
        with self.assertRaises(ValueError):
            load_config(path)

    def test_the_real_config_loads(self):
        config = load_config(Path(__file__).resolve().parents[2] / "pitstop.toml")
        self.assertGreaterEqual(len(config["repo"]), 3)


if __name__ == "__main__":
    unittest.main()
