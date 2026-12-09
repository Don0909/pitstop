# Pitstop

![CI](https://github.com/Don0909/pitstop/actions/workflows/ci.yml/badge.svg)

**Live dashboard:** [don0909.github.io/pitstop](https://don0909.github.io/pitstop/) · **Case study:** [docs/case-study.md](docs/case-study.md)

**Where your CI time goes.** Pitstop reads the history of GitHub Actions, stores every run, job and step, and answers four questions about a repository's CI:

1. **Where does the time go?** Typical and worst-case time of every job and step, and how it changes.
2. **What fails for no reason?** The same commit that fails and then passes when re-run.
3. **What if?** Replay a CI change, such as running only the checks for the parts that changed, over the real history before shipping it.
4. **Did it work?** Before and after a change to the CI.

It started from a real change: in [Iceland Excursions](https://github.com/Don0909/reservas-excursiones-islandia/pull/12) I made CI run only the checks for the parts a commit touches. I first estimated the saving by hand from average job times; Pitstop replays the same rule over the real runs, each with its own times (see [What if](#what-if)).

## Status

| Part | State |
| --- | --- |
| Collector (Python, standard library only) | Done: incremental, stores every attempt, stops cleanly at the API rate limit |
| Metrics and flaky-run detection | Done: p50, p90 and max per workflow, job and step; flaky runs by re-run or by commit |
| "What if" replay | Done: path filters and faster steps, replayed over real push runs with a local clone |
| Dashboard (React, TypeScript) | Done: overview, where the time goes, did it work, flaky runs, what if |
| Nightly collection and GitHub Pages | Done: every night a workflow collects, exports and publishes the site |

## Collector

```
cd collector
python3 -m unittest
python3 -m pitstop collect --repo Don0909/reservas-excursiones-islandia --db pitstop.sqlite
```

- **Incremental.** Listing runs costs one request per 100 runs, so the whole history is walked every time and only attempts not stored yet cost more requests. A second collection with nothing new makes one request per 100 runs.
- **Every attempt.** A failed run that passes when re-run is stored twice, once per attempt. That is how flaky runs will be found.
- **Rate limits.** Without a token GitHub allows 60 requests an hour. When the limit is hit, everything saved so far stays saved, the command exits with code 2 and says when the limit resets; the next collection continues. With `GITHUB_TOKEN` set, or inside GitHub Actions with the workflow's own token, the limit is far higher.
- **No personal data.** The API client keeps only the fields Pitstop uses (run, job and step names, results and times). Actors, commit authors and e-mail addresses never reach the database, the test fixtures or anything published. A test checks the recorded fixture for them.
- **Schema changes** go through numbered migrations, tracked with SQLite's `PRAGMA user_version`.
- **One workflow only.** `--workflow CI` (a name or a file path, repeatable) skips the other workflows before any job is fetched. Collecting only the CI of both portfolio repositories took 57 requests instead of more than the 60 allowed in an hour.

## Report

```
python3 -m pitstop report --repo Don0909/vessel-data-dashboard --db pitstop.sqlite
python3 -m pitstop report --repo Don0909/vessel-data-dashboard --db pitstop.sqlite --json report.json
```

Part of a real report on [Logn](https://github.com/Don0909/vessel-data-dashboard), from 20 runs:

```
Jobs
job                                         runs  p50 s  p90 s  max s  failed
------------------------------------------  ----  -----  -----  -----  ------
CI / End-to-end                             10    128    151    167    0
Deploy demo / Build demo                    5     72     84     90     0
CI / Mobile                                 11    71     85     86     0

Slowest steps
step                                                               runs  p50 s  p90 s  max s  failed  of job
-----------------------------------------------------------------  ----  -----  -----  -----  ------  ------
CI / End-to-end / Run npm run e2e                                  10    90     105    131    0       70%
CI / End-to-end / Run npx playwright install --with-deps chromium  11    20     27     31     0       16%
```

The second row of steps is a finding: every CI run spends about 20 s downloading the same browser, which a cache could save.

- **p50 and p90.** The typical time and the slow-but-normal time, which matters more than the average when a few runs are much slower.
- **Only what ran.** Skipped and cancelled jobs take no time and are left out, so running fewer jobs does not make the remaining ones look faster.
- **Workflows by path.** GitHub's own workflows (code scanning, Dependabot) get a new name on every run, such as "PR #12"; they are grouped by their path instead.
- **Flaky runs.** The same code that fails and then passes: a failed attempt that passes when re-run, or another run of the same workflow, event and commit that passes. A pass on a new commit is a fix, not a flake. Each flaky run names the jobs that failed and then passed.
- **JSON** with the same sections, for the dashboard.

## What if

A scenario is a short TOML file with the CI change to try. Pitstop applies it to the stored push runs and adds up the time saved:

```
python3 -m pitstop whatif --repo Don0909/reservas-excursiones-islandia --db pitstop.sqlite \
  --git ../reservas-excursiones-islandia --scenario ../scenarios/reservas-path-filters.toml
```

```
What if: Iceland Excursions: run only the checks for the parts that changed
18 push runs replayed (0 skipped: commit not in the local clone)
Runner time: 1235 s -> 794 s (35.7% less)
Waiting time: 777 s -> 648 s (16.6% less)
Runs where every job is skipped: 4
```

That is the change from PR #12, replayed over the 18 push runs before it. My hand estimate had said 43% less runner time; it used average job times and also counted early commits from before the CI existed. Replaying the real runs gives 35.7%, and shows the part that matters to whoever waits for CI: 16.6% less, because the slowest job still runs whenever its files change.

| Rule | What it models |
| --- | --- |
| `only_if_changed` | A job runs only when one of its paths changed (`**` crosses folders, `*` stays in one) |
| `speed_up_step` | A step keeps only part of its time, such as a download a cache would save |
| `extra_job_seconds` | A new job every run waits for, such as the change detector a path filter needs |
| `before` | Replay only runs created before a date, for a change that already shipped |

- **Runner time** is the sum of all job times, what a team pays for. **Waiting time** is the longest job of each run plus any extra job, because jobs run side by side.
- **Changed files come from git.** `git diff` against the first parent of each pushed commit, in a local clone, so a replay costs no API requests. Pull-request runs are left out: their diff depends on the base branch at the time.
- **Missing commits are counted, not guessed.** A commit the clone does not have is reported and left out.
- Examples in `scenarios/`: the path filters above, and caching the Playwright browser in Logn, which would cut waiting time by 11.5%.

## Dashboard

```
cd collector
python3 -m pitstop export --config ../pitstop.toml --db pitstop.sqlite --clones ../clones --out ../web/public/reports
cd ../web
npm install
npm run dev
```

`pitstop.toml` says what the dashboard shows: each repository, the workflow to analyse, the CI changes to mark on its timeline, and the what-if scenarios to replay. `export` writes the JSON files the site reads; the site has no server.

- **Overview.** One card per repository: typical and slow wait, flaky runs, the weekly trend, and the biggest opportunity, the largest step of the slowest job.
- **Where the time goes.** Each job as a bar as long as its typical time, split into its steps in the order they run; a tick marks the p90. Steps shorter than 4% of the axis merge into one segment that says how many steps it holds, and the same numbers are in a table for screen readers.
- **Did it work?** The typical wait week by week with every marked change, and before and after each one. Pitstop gives no verdict until there are 5 runs on each side of a change: with 3 runs after PR #12, two of which ran every check because they changed the workflow itself, any number would mislead. The after bar turns blue only for a real improvement.
- **What if.** Each scenario's runner and waiting time before and after, with values written next to every bar, and a strip with one column per run: filled when a job would run, a dashed outline when it would be skipped.
- **Palette.** Wada Sanzo's combination 255, from *A Dictionary of Color Combinations*: Black, Raw Sienna for what is slow, Calamine Blue for what got better, Pyrite Yellow for accents. Orange against blue stays apart for every common colour-vision deficiency; text contrast is 5.4:1 or more on every surface. The layout started as mockups in Google Stitch, in `docs/mockups/`.
- **Tests.** Vitest and Testing Library on the real exported files, with axe accessibility checks on every page.

## Nightly collection

`.github/workflows/publish.yml` runs every night at 03:17 UTC, on every push to `main`, and by hand. It collects the new runs with the workflow's own token, clones the repositories (trees only, no file contents) for the what-if replays, exports the JSON, builds the site and publishes it on GitHub Pages. The SQLite database is not in git: it lives in the Actions cache between runs, and if the cache is gone the collector rebuilds it from the API in one run. The JSON files in `web/public/reports` are a snapshot for local development and the tests.

### Tests

The tests run against real API answers recorded with:

```
python3 -m pitstop record --repo Don0909/reservas-excursiones-islandia --runs 6 --out tests/fixtures/reservas-6-runs.json
```

The recorder slims every answer the same way the client does before writing it, and the replay transport fails a test on any request that is not in the fixture, so the tests never touch the network.

## Project layout

```
collector/pitstop/   API client, SQLite store, collector, metrics, flaky runs, report, what-if replay, command line, fixture recorder
scenarios/           example what-if scenarios
collector/tests/     unit tests and recorded API answers
web/                 dashboard: React, TypeScript, Vite, Tailwind, TanStack Query, d3
web/public/reports/ JSON written by `export`
pitstop.toml         repositories, changes and scenarios the dashboard shows
docs/mockups/        the Stitch mockups the dashboard started from
.github/workflows/   CI for this repository
```
