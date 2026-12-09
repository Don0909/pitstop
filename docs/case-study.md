# Pitstop: case study

How I built a tool to measure where CI time goes, and what it taught me about my own numbers. All data is the real GitHub Actions history of my public portfolio repositories.

## The problem

Waiting for CI is time a developer cannot spend on anything else, and the usual view of it, a list of runs with a duration each, hides three things:

1. **Which step is slow.** A 77-second job is a number; "the web build is a third of it" is something you can act on.
2. **Which failures are not real.** A run that fails and passes when re-run costs a context switch and teaches people to ignore red.
3. **What a change would save before you make it.** Most CI changes are argued from intuition, then never measured afterwards.

## What I built

- **A collector** in Python with only the standard library. It walks the GitHub Actions API for each repository, keeps every attempt of every run, and stores runs, jobs and steps in SQLite with numbered migrations.
- **Metrics**: typical (p50) and slow (p90) time per workflow, job and step, and flaky runs.
- **What if**: a scenario file describes a CI change, and Pitstop replays it over the real runs.
- **A dashboard** in React and TypeScript, published on GitHub Pages and refreshed every night by a workflow.

## Decisions and trade-offs

- **Keep only what is used.** The API client copies the fields Pitstop reads and drops the rest, so actors, commit authors and e-mail addresses never reach the database, the test fixtures or the published site. A test checks the recorded fixture for them.
- **Every attempt is a row.** A failed attempt that passes on re-run is the clearest sign of a flaky run, so attempts are never overwritten.
- **Walk the whole history each time.** Listing runs costs one request per 100 runs; only attempts not stored yet cost more. That is simpler than tracking a cursor, and a collection cut short by the rate limit simply continues next time.
- **p50 and p90, not the average.** A few very slow runs move an average but not what a developer usually waits. Skipped and cancelled jobs are left out, because they take no time and would make running fewer jobs look like faster jobs.
- **Group workflows by file path.** GitHub's own workflows (code scanning, Dependabot) get a new name on every run, such as "PR #12".
- **Changed files from git, not the API.** A replay needs the files each pushed commit changed. A local clone answers that for free and offline; pull-request runs are left out because their diff depends on the base branch at the time.
- **No server.** The collector exports JSON and the site is static. The nightly workflow keeps the database in the Actions cache and uses its own token, so no personal token exists anywhere.
- **Colour that does not carry meaning alone.** The palette is Wada Sanzo's combination 255: Raw Sienna for slow, Calamine Blue for better. Orange against blue stays apart for every common colour-vision deficiency, and every bar has its value written next to it.

## What went wrong, and what I changed

- **My own estimate was wrong.** In [Iceland Excursions](https://github.com/Don0909/reservas-excursiones-islandia/pull/12) I made CI run only the checks for the parts a commit touches, and estimated by hand that it cut total job time by 43%. That estimate used average job times and counted early commits from before the CI existed. Pitstop replayed the same rule over the 18 real push runs before the change: **36% less runner time and 17% less waiting**, with 4 of the 18 runs needing no check at all. I [corrected the README](https://github.com/Don0909/reservas-excursiones-islandia/pull/13) with the measured numbers.
- **The first "did it work?" would have lied.** Right after the change, the dashboard showed the typical wait going from 38 s to 81 s. There were only 3 runs after the change, and two of them ran every check because they changed the workflow file itself; the 38 s also included weeks when the CI was much smaller. Pitstop now gives no verdict until there are 5 runs on each side of a change, and says so on screen.
- **The rate limit ran out.** Without a token GitHub allows 60 requests an hour, and the first collection spent them on GitHub's own workflows. A `--workflow` filter skips other workflows before any job is fetched: collecting the CI of both repositories took 57 requests. In the nightly workflow the token raises the limit.

## Results

| | Measured |
| --- | --- |
| A README-only pull request, before the path filters | about 84 s of CI |
| The same kind of pull request after them ([#13](https://github.com/Don0909/reservas-excursiones-islandia/pull/13)) | 10 s: the change detector, every other job skipped |
| Path filters replayed over 18 push runs | 36% less runner time, 17% less waiting |
| Logn: the end-to-end test step | 72% of its job |
| Logn: caching the Playwright browser, replayed | 12% less waiting |

## What I would do next

- **Flaky tests, not only flaky runs**: upload test reports (JUnit) as artifacts and find the single test that fails and passes on the same commit.
- **Pull-request runs in what-if**: diff against the merge base of each pull request.
- **Affected packages from the dependency graph**: read imports and package files to work out what a change touches, instead of writing path filters by hand.
- **An alert when p90 regresses**: a comment on the pull request that made CI slower, with the step that grew.
