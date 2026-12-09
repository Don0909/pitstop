"""Command line.

python3 -m pitstop collect --repo OWNER/NAME [--repo ...] --db pitstop.sqlite
python3 -m pitstop record --repo OWNER/NAME --runs 10 --out tests/fixtures/NAME.json

A token in GITHUB_TOKEN raises the limit from 60 to thousands of requests an
hour; in GitHub Actions the workflow's own token is enough.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import store
from .collect import collect
from .fixtures import RecordingTransport
from .github import GitHubClient


def run_collect(args: argparse.Namespace) -> int:
    client = GitHubClient(token=os.environ.get("GITHUB_TOKEN"))
    connection = store.connect(args.db)
    exit_code = 0
    for repo in args.repo:
        result = collect(client, connection, repo, max_pages=args.max_pages)
        print(
            f"{repo}: {result.saved} new attempts, {result.already_stored} already stored, "
            f"{result.still_running} still running, {result.requests} requests"
        )
        if not result.complete:
            print(f"Rate limit reached; it resets at {result.rate_limited_until} (Unix time).", file=sys.stderr)
            exit_code = 2
            break
    return exit_code


def run_record(args: argparse.Namespace) -> int:
    transport = RecordingTransport()
    client = GitHubClient(token=os.environ.get("GITHUB_TOKEN"), transport=transport)
    runs = list(client.workflow_runs(args.repo, per_page=args.runs, max_pages=1))
    for run in runs:
        if run["status"] != "completed":
            continue
        for attempt in range(1, run["run_attempt"] + 1):
            if attempt < run["run_attempt"]:
                client.run_attempt(args.repo, run["id"], attempt)
            client.attempt_jobs(args.repo, run["id"], attempt)
    transport.save(args.out)
    print(f"Recorded {len(transport.recorded)} answers ({client.requests_made} requests) to {args.out}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="pitstop", description="Where your CI time goes.")
    commands = parser.add_subparsers(dest="command", required=True)

    collect_cmd = commands.add_parser("collect", help="store new GitHub Actions runs in SQLite")
    collect_cmd.add_argument("--repo", action="append", required=True, help="OWNER/NAME; repeat for more")
    collect_cmd.add_argument("--db", type=Path, default=Path("pitstop.sqlite"))
    collect_cmd.add_argument("--max-pages", type=int, default=10, help="pages of 100 runs to walk (default: 10)")
    collect_cmd.set_defaults(handler=run_collect)

    record_cmd = commands.add_parser("record", help="save slimmed API answers as a test fixture")
    record_cmd.add_argument("--repo", required=True)
    record_cmd.add_argument("--runs", type=int, default=10)
    record_cmd.add_argument("--out", type=Path, required=True)
    record_cmd.set_defaults(handler=run_record)

    args = parser.parse_args()
    sys.exit(args.handler(args))


if __name__ == "__main__":
    main()
