"""Command line.

python3 -m pitstop collect --repo OWNER/NAME [--repo ...] --db pitstop.sqlite
python3 -m pitstop record --repo OWNER/NAME --runs 10 --out tests/fixtures/NAME.json
python3 -m pitstop report --repo OWNER/NAME --db pitstop.sqlite [--json report.json]
python3 -m pitstop whatif --repo OWNER/NAME --db pitstop.sqlite --git ../clone --scenario rules.toml
python3 -m pitstop export --config ../pitstop.toml --db pitstop.sqlite --clones ../clones --out ../web/public/reports

A token in GITHUB_TOKEN raises the limit from 60 to thousands of requests an
hour; in GitHub Actions the workflow's own token is enough.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import store
from .collect import collect
from .fixtures import RecordingTransport
from .github import GitHubClient
from .report import build_report, format_text
from . import export as exporter
from . import whatif


def run_collect(args: argparse.Namespace) -> int:
    client = GitHubClient(token=os.environ.get("GITHUB_TOKEN"))
    connection = store.connect(args.db)
    exit_code = 0
    for repo in args.repo:
        result = collect(client, connection, repo, max_pages=args.max_pages, workflows=set(args.workflow or []))
        print(
            f"{repo}: {result.saved} new attempts, {result.already_stored} already stored, "
            f"{result.still_running} still running, {result.filtered_out} other workflows, {result.requests} requests"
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


def run_report(args: argparse.Namespace) -> int:
    if not args.db.exists():
        print(f"No database at {args.db}; run `collect` first.", file=sys.stderr)
        return 1
    connection = store.connect(args.db)
    reports = [build_report(connection, repo, top_steps=args.top) for repo in args.repo]
    if args.json:
        args.json.write_text(json.dumps(reports, indent=1) + "\n", encoding="utf-8")
        print(f"Wrote {len(reports)} report(s) to {args.json}")
    else:
        print("\n".join(format_text(report) for report in reports))
    return 0


def run_whatif(args: argparse.Namespace) -> int:
    if not args.db.exists():
        print(f"No database at {args.db}; run `collect` first.", file=sys.stderr)
        return 1
    scenario = whatif.load_scenario(args.scenario)
    result = whatif.replay(store.connect(args.db), args.repo, scenario, args.git)
    if args.json:
        summary = result.summary() | {"runs_detail": [
            {"run_id": r.run_id, "head_sha": r.head_sha, "title": r.title, "extra": r.extra,
             "jobs": [vars(j) for j in r.jobs]} for r in result.runs
        ]}
        args.json.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
        print(f"Wrote the replay to {args.json}")
    else:
        print(whatif.format_text(result), end="")
    return 0


def run_export(args: argparse.Namespace) -> int:
    if not args.db.exists():
        print(f"No database at {args.db}; run `collect` first.", file=sys.stderr)
        return 1
    config = exporter.load_config(args.config)
    counts = exporter.export(store.connect(args.db), config, args.config.parent, args.clones, args.out)
    print(f"Wrote {counts['repos']} repositories and {counts['scenarios']} scenarios to {args.out}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="pitstop", description="Where your CI time goes.")
    commands = parser.add_subparsers(dest="command", required=True)

    collect_cmd = commands.add_parser("collect", help="store new GitHub Actions runs in SQLite")
    collect_cmd.add_argument("--repo", action="append", required=True, help="OWNER/NAME; repeat for more")
    collect_cmd.add_argument("--db", type=Path, default=Path("pitstop.sqlite"))
    collect_cmd.add_argument("--workflow", action="append", help="only this workflow name or file path; repeat for more")
    collect_cmd.add_argument("--max-pages", type=int, default=10, help="pages of 100 runs to walk (default: 10)")
    collect_cmd.set_defaults(handler=run_collect)

    record_cmd = commands.add_parser("record", help="save slimmed API answers as a test fixture")
    record_cmd.add_argument("--repo", required=True)
    record_cmd.add_argument("--runs", type=int, default=10)
    record_cmd.add_argument("--out", type=Path, required=True)
    record_cmd.set_defaults(handler=run_record)

    report_cmd = commands.add_parser("report", help="typical and slow times, slowest steps, flaky runs")
    report_cmd.add_argument("--repo", action="append", required=True, help="OWNER/NAME; repeat for more")
    report_cmd.add_argument("--db", type=Path, default=Path("pitstop.sqlite"))
    report_cmd.add_argument("--top", type=int, default=10, help="how many slow steps to list (default: 10)")
    report_cmd.add_argument("--json", type=Path, metavar="FILE", help="write the reports as JSON instead")
    report_cmd.set_defaults(handler=run_report)

    whatif_cmd = commands.add_parser("whatif", help="replay a CI change over the stored push runs")
    whatif_cmd.add_argument("--repo", required=True, help="OWNER/NAME")
    whatif_cmd.add_argument("--db", type=Path, default=Path("pitstop.sqlite"))
    whatif_cmd.add_argument("--git", type=Path, required=True, help="local clone of the repository")
    whatif_cmd.add_argument("--scenario", type=Path, required=True, help="TOML file with the rules")
    whatif_cmd.add_argument("--json", type=Path, metavar="FILE", help="write the replay as JSON instead")
    whatif_cmd.set_defaults(handler=run_whatif)

    export_cmd = commands.add_parser("export", help="write the JSON files the dashboard reads")
    export_cmd.add_argument("--config", type=Path, default=Path("../pitstop.toml"))
    export_cmd.add_argument("--db", type=Path, default=Path("pitstop.sqlite"))
    export_cmd.add_argument("--clones", type=Path, help="folder with a clone of each repository, for what-if")
    export_cmd.add_argument("--out", type=Path, default=Path("../web/public/reports"))
    export_cmd.set_defaults(handler=run_export)

    args = parser.parse_args()
    sys.exit(args.handler(args))


if __name__ == "__main__":
    main()
