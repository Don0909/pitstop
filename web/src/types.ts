/** The JSON files written by `python3 -m pitstop export`. Times are in seconds. */

export interface Stats {
  p50: number;
  p90: number;
  max: number;
  samples: number;
}

export interface Step {
  name: string;
  p50: number;
}

export interface Job extends Stats {
  name: string;
  failures: number;
  steps: Step[];
}

export interface Opportunity {
  job: string;
  step: string;
  p50: number;
  share: number;
}

export interface Week {
  /** Monday of the week, as YYYY-MM-DD. */
  week: string;
  p50: number;
  runs: number;
}

export interface Side {
  runs: number;
  p50: number;
}

export interface Change {
  at: string;
  label: string;
  url: string | null;
  before: Side | null;
  after: Side | null;
  /** True when both sides have at least `min_runs` runs. */
  enough: boolean;
  min_runs: number;
}

export interface FlakyRun {
  workflow: string;
  event: string;
  head_sha: string;
  kind: "re-run" | "same commit";
  failed_run: number;
  failed_attempt: number;
  passed_run: number;
  passed_attempt: number;
  failed_at: string;
  jobs: string[];
  url: string;
}

export interface RepoReport {
  name: string;
  title: string;
  workflow: string;
  runs: number;
  from: string | null;
  to: string | null;
  wait: Stats | null;
  jobs: Job[];
  opportunity: Opportunity | null;
  weekly: Week[];
  changes: Change[];
  flaky: FlakyRun[];
}

export interface RepoSummary {
  name: string;
  title: string;
  file: string;
  runs: number;
  last_run: string | null;
  wait: Stats | null;
  flaky: number;
  weekly: Week[];
  opportunity: Opportunity | null;
}

export interface ReportIndex {
  generated_at: string;
  repos: RepoSummary[];
}

export interface ReplayJob {
  name: string;
  before: number;
  /** 0 when the scenario would skip the job. */
  after: number;
}

export interface ReplayRun {
  run_id: number;
  head_sha: string;
  title: string | null;
  jobs: ReplayJob[];
}

export interface Scenario {
  repo: string;
  scenario: string;
  rules: string;
  runs: number;
  runs_with_no_jobs: number;
  missing_commits: number;
  job_seconds_before: number;
  job_seconds_after: number;
  job_seconds_saved_pct: number;
  wait_seconds_before: number;
  wait_seconds_after: number;
  wait_saved_pct: number;
  jobs: string[];
  runs_detail: ReplayRun[];
}
