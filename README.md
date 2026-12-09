# Pitstop

**Where your CI time goes.** Pitstop reads the history of GitHub Actions, stores every run, job and step, and answers four questions about a repository's CI:

1. **Where does the time go?** Typical and worst-case time of every job and step, and how it changes.
2. **What fails for no reason?** The same commit that fails and then passes when re-run.
3. **What if?** Replay a CI change, such as running only the checks for the parts that changed, over the real history before shipping it.
4. **Did it work?** Before and after a change to the CI.

It started from a real change: in [Iceland Excursions](https://github.com/Don0909/reservas-excursiones-islandia/pull/12) I made CI run only the checks for the parts a commit touches. Replaying that rule over the last 40 commits showed 6 that needed no checks at all and 43% less total job time. Pitstop turns that one-off measurement into a tool.

## Status

| Part | State |
| --- | --- |
| Collector (Python, standard library only) | Done: incremental, stores every attempt, stops cleanly at the API rate limit |
| Metrics and flaky-run detection | Next |
| "What if" replay | Planned |
| Dashboard (React, TypeScript) on GitHub Pages | Planned |
| Nightly collection in GitHub Actions | Planned |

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

### Tests

The tests run against real API answers recorded with:

```
python3 -m pitstop record --repo Don0909/reservas-excursiones-islandia --runs 6 --out tests/fixtures/reservas-6-runs.json
```

The recorder slims every answer the same way the client does before writing it, and the replay transport fails a test on any request that is not in the fixture, so the tests never touch the network.

## Project layout

```
collector/pitstop/   API client, SQLite store, collector, command line, fixture recorder
collector/tests/     unit tests and recorded API answers
.github/workflows/   CI for this repository
```
