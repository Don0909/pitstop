import subprocess
import tempfile
import unittest
from pathlib import Path

from pitstop import store
from pitstop.whatif import (
    OnlyIfChanged,
    Scenario,
    SpeedUpStep,
    changed_files,
    glob_regex,
    load_scenario,
    replay,
)

from .helpers import save


def git(folder: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(folder), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


def commit(folder: Path, files: dict[str, str], message: str) -> str:
    for name, text in files.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", message)
    return git(folder, "rev-parse", "HEAD")


JOBS = (
    ("API", "success", 20, ()),
    ("Web", "success", 30, ()),
    ("Guide app", "success", 80, (("install", "success", 20), ("build", "success", 50))),
)
FILTERS = Scenario(
    name="path filters",
    only_if_changed=[
        OnlyIfChanged("CI", "API", ["api/**"]),
        OnlyIfChanged("CI", "Web", ["web/**"]),
        OnlyIfChanged("CI", "Guide app", ["mobile/**", "web/src/**"]),
    ],
    extra_job_seconds=5,
)


class GlobTest(unittest.TestCase):
    def test_double_star_crosses_folders(self):
        self.assertTrue(glob_regex("web/**").match("web/src/pages/Home.tsx"))
        self.assertFalse(glob_regex("web/**").match("webby/x"))

    def test_single_star_stays_in_one_folder(self):
        self.assertTrue(glob_regex("*.md").match("README.md"))
        self.assertFalse(glob_regex("*.md").match("docs/case-study.md"))
        self.assertTrue(glob_regex("**/*.md").match("docs/case-study.md"))
        self.assertTrue(glob_regex("**/*.md").match("README.md"))


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        git(self.folder, "init", "-q")
        first = commit(self.folder, {"api/a.ts": "1", "web/src/b.ts": "1", "mobile/c.ts": "1"}, "start")
        docs = commit(self.folder, {"README.md": "docs"}, "docs only")
        api = commit(self.folder, {"api/a.ts": "2"}, "api only")
        web = commit(self.folder, {"web/src/b.ts": "2"}, "web source")
        self.shas = [first, docs, api, web]
        self.db = store.connect(":memory:")
        for i, sha in enumerate(self.shas):
            save(self.db, run_id=i + 1, sha=sha, start=i * 1000, jobs=JOBS)

    def tearDown(self):
        subprocess.run(["rm", "-rf", str(self.folder)], check=True)

    def test_changed_files_come_from_the_first_parent(self):
        self.assertEqual(changed_files(self.folder, self.shas[1]), ["README.md"])
        self.assertEqual(sorted(changed_files(self.folder, self.shas[0])), ["api/a.ts", "mobile/c.ts", "web/src/b.ts"])
        self.assertIsNone(changed_files(self.folder, "0" * 40))

    def test_path_filters_skip_jobs_whose_paths_did_not_change(self):
        result = replay(self.db, "o/r", FILTERS, self.folder)
        by_sha = {r.head_sha: [j.name for j in r.jobs if j.after] for r in result.runs}
        self.assertEqual(by_sha[self.shas[1]], [])
        self.assertEqual(by_sha[self.shas[2]], ["API"])
        self.assertEqual(sorted(by_sha[self.shas[3]]), ["Guide app", "Web"])

    def test_summary_counts_runner_and_waiting_time(self):
        s = replay(self.db, "o/r", FILTERS, self.folder).summary()
        self.assertEqual(s["runs"], 4)
        self.assertEqual(s["runs_with_no_jobs"], 1)
        self.assertEqual(s["job_seconds_before"], 4 * 130)
        # first: all 130 + 5; docs: 5; api: 20 + 5; web: 30 + 80 + 5
        self.assertEqual(s["job_seconds_after"], 135 + 5 + 25 + 115)
        self.assertEqual(s["wait_seconds_before"], 4 * 80)
        self.assertEqual(s["wait_seconds_after"], 85 + 5 + 25 + 85)

    def test_speeding_up_a_step(self):
        cache = Scenario(name="cache", speed_up_step=[SpeedUpStep("CI", "Guide app", "install", keep=0.25)])
        s = replay(self.db, "o/r", cache, self.folder).summary()
        self.assertEqual(s["job_seconds_after"], 4 * (130 - 15))

    def test_runs_missing_from_the_clone_are_reported_not_guessed(self):
        save(self.db, run_id=99, sha="f" * 40, start=9000, jobs=JOBS)
        result = replay(self.db, "o/r", FILTERS, self.folder)
        self.assertEqual(result.missing_commits, ["f" * 40])
        self.assertEqual(len(result.runs), 4)

    def test_pull_request_runs_are_not_replayed(self):
        save(self.db, run_id=50, sha=self.shas[1], event="pull_request", start=5000, jobs=JOBS)
        self.assertEqual(len(replay(self.db, "o/r", FILTERS, self.folder).runs), 4)

    def test_only_the_last_attempt_counts(self):
        save(self.db, run_id=2, attempt=2, sha=self.shas[1], start=1500, jobs=JOBS)
        self.assertEqual(len(replay(self.db, "o/r", FILTERS, self.folder).runs), 4)

    def test_only_runs_before_the_date(self):
        scenario = Scenario(name="early", only_if_changed=FILTERS.only_if_changed, before="2026-12-01T10:20:00Z")
        self.assertEqual(len(replay(self.db, "o/r", scenario, self.folder).runs), 2)


class ScenarioFileTest(unittest.TestCase):
    def write(self, text: str) -> Path:
        path = Path(tempfile.mkdtemp()) / "rules.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_reads_both_kinds_of_rule(self):
        scenario = load_scenario(self.write(
            'name = "test"\nextra_job_seconds = 7\n'
            '[[only_if_changed]]\nworkflow = "CI"\njob = "Web"\npaths = ["web/**"]\n'
            '[[speed_up_step]]\nworkflow = "CI"\njob = "E2E"\nstep = "install"\nkeep = 0.2\n'
        ))
        self.assertEqual((scenario.name, scenario.extra_job_seconds), ("test", 7))
        self.assertEqual(scenario.only_if_changed[0].paths, ["web/**"])
        self.assertEqual(scenario.speed_up_step[0].keep, 0.2)

    def test_refuses_a_keep_above_one(self):
        with self.assertRaises(ValueError):
            load_scenario(self.write('[[speed_up_step]]\nworkflow = "CI"\njob = "E2E"\nstep = "x"\nkeep = 2\n'))

    def test_refuses_an_empty_file(self):
        with self.assertRaises(ValueError):
            load_scenario(self.write('name = "nothing"\n'))

    def test_example_scenarios_load(self):
        folder = Path(__file__).resolve().parents[2] / "scenarios"
        files = sorted(folder.glob("*.toml"))
        self.assertTrue(files)
        for path in files:
            load_scenario(path)


if __name__ == "__main__":
    unittest.main()

