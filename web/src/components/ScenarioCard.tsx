import { formatChange, formatSeconds, shortSha } from "../lib/format";
import { initials } from "../lib/initials";
import type { Scenario } from "../types";

function BeforeAfter({
  title,
  before,
  after,
}: {
  title: string;
  before: number;
  after: number;
}) {
  const longest = Math.max(before, after, 1);
  const rows = [
    {
      label: "Before",
      value: before,
      color: "var(--before)",
      text: "text-fg",
      note: "",
    },
    {
      label: "After",
      value: after,
      color: "var(--good)",
      text: "text-good",
      note: ` (${formatChange(before, after)})`,
    },
  ];
  return (
    <div>
      <h3 className="text-sm font-medium text-ink">{title}</h3>
      <dl className="mt-2 space-y-1.5">
        {rows.map((row) => (
          <div
            key={row.label}
            className="grid grid-cols-[3.5rem_1fr] items-center gap-3"
          >
            <dt className="text-xs text-muted">{row.label}</dt>
            <dd className="flex items-center gap-2">
              <span
                className="block h-3 rounded-sm"
                style={{
                  width: `${(row.value / longest) * 75}%`,
                  background: row.color,
                }}
              />
              <span
                className={`font-mono text-xs whitespace-nowrap ${row.text}`}
              >
                {formatSeconds(row.value)}
                {row.note}
              </span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/**
 * One column per replayed run, one cell per job: filled when the job would
 * still run, a dashed outline when the scenario would skip it.
 */
function RunStrip({ scenario }: { scenario: Scenario }) {
  const letters = initials(scenario.jobs);
  return (
    <div>
      <div
        className="flex items-end gap-1 overflow-x-auto pb-1"
        aria-hidden="true"
      >
        <div className="mr-1 flex flex-col gap-1 font-mono text-xs text-muted">
          {scenario.jobs.map((job) => (
            <span key={job} className="flex h-4 items-center" title={job}>
              {letters[job]}
            </span>
          ))}
        </div>
        {scenario.runs_detail.map((run) => (
          <div
            key={run.run_id}
            className="flex flex-col gap-1"
            title={`${shortSha(run.head_sha)} ${run.title ?? ""}`}
          >
            {scenario.jobs.map((job) => {
              const result = run.jobs.find((j) => j.name === job);
              const runs = result ? result.after > 0 : false;
              return (
                <span
                  key={job}
                  className={`block h-4 w-3.5 rounded-sm ${runs ? "bg-good" : "border border-dashed border-muted"}`}
                />
              );
            })}
          </div>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-muted">
        <span className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="inline-block h-3 w-2.5 rounded-sm bg-good"
          />{" "}
          Would run
        </span>
        <span className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="inline-block h-3 w-2.5 rounded-sm border border-dashed border-muted"
          />{" "}
          Would be skipped
        </span>
        <span>
          {scenario.jobs.map((job) => `${letters[job]} ${job}`).join(" · ")}
        </span>
      </div>
      <details className="mt-3 text-sm">
        <summary className="cursor-pointer text-fg hover:text-ink">
          Runs as a table
        </summary>
        <table className="mt-2 w-full text-xs">
          <caption className="sr-only">
            Which jobs each replayed run would start
          </caption>
          <thead className="text-muted">
            <tr>
              <th scope="col" className="py-1 text-left font-normal">
                Commit
              </th>
              <th scope="col" className="py-1 text-left font-normal">
                Would run
              </th>
              <th scope="col" className="py-1 text-left font-normal">
                Would be skipped
              </th>
            </tr>
          </thead>
          <tbody>
            {scenario.runs_detail.map((run) => (
              <tr key={run.run_id} className="border-t border-line">
                <td className="py-1 pr-3 text-fg">
                  <span className="font-mono">{shortSha(run.head_sha)}</span>{" "}
                  {run.title}
                </td>
                <td className="py-1 pr-3 text-good">
                  {run.jobs
                    .filter((j) => j.after > 0)
                    .map((j) => j.name)
                    .join(", ") || "none"}
                </td>
                <td className="py-1 text-fg">
                  {run.jobs
                    .filter((j) => j.after === 0)
                    .map((j) => j.name)
                    .join(", ") || "none"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

export function ScenarioCard({ scenario }: { scenario: Scenario }) {
  const skipsJobs = scenario.runs_detail.some((r) =>
    r.jobs.some((j) => j.after === 0),
  );
  return (
    <article className="rounded-lg border border-line bg-surface p-5">
      <header className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold text-ink">
          {scenario.scenario}
        </h2>
        <p className="font-mono text-xs text-muted">
          {scenario.runs} push runs replayed
          {scenario.missing_commits > 0 &&
            `, ${scenario.missing_commits} skipped`}
        </p>
      </header>
      <div className="mt-4 grid gap-5 md:grid-cols-2">
        <BeforeAfter
          title="Runner time"
          before={scenario.job_seconds_before}
          after={scenario.job_seconds_after}
        />
        <BeforeAfter
          title="Waiting time"
          before={scenario.wait_seconds_before}
          after={scenario.wait_seconds_after}
        />
      </div>
      <p className="mt-3 text-xs text-muted">
        Runner time adds up every job. Waiting time is the longest job of each
        run, because jobs run side by side.
      </p>
      {skipsJobs && (
        <div className="mt-5 border-t border-line pt-4">
          <h3 className="text-sm font-medium text-ink">Run by run</h3>
          <p className="mt-0.5 mb-3 text-xs text-fg">
            {scenario.runs_with_no_jobs} of {scenario.runs} runs would start no
            job at all.
          </p>
          <RunStrip scenario={scenario} />
        </div>
      )}
      <details className="mt-4 text-sm">
        <summary className="cursor-pointer text-fg hover:text-ink">
          Rules
        </summary>
        <pre className="mt-2 overflow-x-auto rounded-md bg-canvas p-3 font-mono text-xs text-fg">
          {scenario.rules}
        </pre>
      </details>
    </article>
  );
}
