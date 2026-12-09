import json
import unittest

from pitstop.github import GitHubClient, GitHubError, RateLimited, slim_job, slim_run

API = "https://api.github.com"


def answer(body: dict, status: int = 200, headers: dict | None = None):
    return status, headers or {}, json.dumps(body).encode()


class FakeTransport:
    def __init__(self, answers: dict):
        self.answers = answers
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        return self.answers[url]


def run(run_id: int, **extra) -> dict:
    base = {
        "id": run_id,
        "name": "CI",
        "path": ".github/workflows/ci.yml",
        "event": "push",
        "head_branch": "main",
        "head_sha": "abc",
        "display_title": "Fix",
        "status": "completed",
        "conclusion": "success",
        "run_attempt": 1,
        "created_at": "2026-12-01T10:00:00Z",
        "run_started_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-01T10:01:00Z",
    }
    return base | extra


class SlimTest(unittest.TestCase):
    def test_personal_fields_never_leave_the_client(self):
        raw = run(1) | {
            "actor": {"login": "someone", "avatar_url": "x"},
            "head_commit": {"author": {"email": "someone@example.com"}, "message": "Fix"},
        }
        slim = json.dumps(slim_run(raw))
        for word in ("actor", "author", "email", "avatar", "login"):
            self.assertNotIn(word, slim)

    def test_jobs_keep_their_steps(self):
        job = {"id": 7, "run_id": 1, "run_attempt": 1, "name": "Web", "runner_name": "x",
               "steps": [{"number": 1, "name": "Set up job", "status": "completed", "conclusion": "success",
                          "started_at": "a", "completed_at": "b"}]}
        slim = slim_job(job)
        self.assertNotIn("runner_name", slim)
        self.assertEqual(slim["steps"][0]["name"], "Set up job")


class ClientTest(unittest.TestCase):
    def test_follows_next_links_up_to_max_pages(self):
        page1 = f"{API}/repos/o/r/actions/runs?per_page=2"
        page2 = f"{API}/repositories/9/actions/runs?per_page=2&page=2"
        page3 = f"{API}/repositories/9/actions/runs?per_page=2&page=3"
        transport = FakeTransport({
            page1: answer({"workflow_runs": [run(5), run(4)]}, headers={"link": f'<{page2}>; rel="next"'}),
            page2: answer({"workflow_runs": [run(3), run(2)]}, headers={"link": f'<{page3}>; rel="next"'}),
        })
        client = GitHubClient(transport=transport)
        ids = [r["id"] for r in client.workflow_runs("o/r", per_page=2, max_pages=2)]
        self.assertEqual(ids, [5, 4, 3, 2])
        self.assertEqual(client.requests_made, 2)

    def test_sends_the_token_only_when_there_is_one(self):
        url = f"{API}/repos/o/r/actions/runs?per_page=100"
        transport = FakeTransport({url: answer({"workflow_runs": []})})
        list(GitHubClient(transport=transport).workflow_runs("o/r"))
        list(GitHubClient(token="t0ken", transport=transport).workflow_runs("o/r"))
        self.assertNotIn("Authorization", transport.calls[0][1])
        self.assertEqual(transport.calls[1][1]["Authorization"], "Bearer t0ken")

    def test_rate_limit_is_its_own_error(self):
        url = f"{API}/repos/o/r/actions/runs?per_page=100"
        transport = FakeTransport({url: answer({}, 403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1765300000"})})
        with self.assertRaises(RateLimited) as caught:
            list(GitHubClient(transport=transport).workflow_runs("o/r"))
        self.assertEqual(caught.exception.reset_at, 1765300000)

    def test_other_errors_are_reported(self):
        url = f"{API}/repos/o/r/actions/runs?per_page=100"
        transport = FakeTransport({url: answer({"message": "Not Found"}, 404)})
        with self.assertRaises(GitHubError):
            list(GitHubClient(transport=transport).workflow_runs("o/r"))


if __name__ == "__main__":
    unittest.main()
