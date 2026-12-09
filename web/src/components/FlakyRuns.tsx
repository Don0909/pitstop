import { formatDate, shortSha } from "../lib/format";
import type { FlakyRun } from "../types";
import { EmptyMessage } from "./StatusMessage";

export function FlakyRuns({ runs }: { runs: FlakyRun[] }) {
  if (runs.length === 0) {
    return (
      <EmptyMessage>
        No flaky runs. Every failure here was followed by a change to the code,
        not by a pass on the same commit.
      </EmptyMessage>
    );
  }
  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full text-sm">
        <caption className="sr-only">
          Runs that failed and then passed with no change to the code
        </caption>
        <thead className="bg-surface text-xs text-muted">
          <tr>
            <th scope="col" className="px-4 py-2 text-left font-normal">
              Failed
            </th>
            <th scope="col" className="px-4 py-2 text-left font-normal">
              How it passed
            </th>
            <th scope="col" className="px-4 py-2 text-left font-normal">
              Jobs that failed, then passed
            </th>
            <th scope="col" className="px-4 py-2 text-left font-normal">
              Commit
            </th>
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr
              key={`${run.failed_run}-${run.failed_attempt}`}
              className="border-t border-line"
            >
              <td className="px-4 py-2 text-fg">{formatDate(run.failed_at)}</td>
              <td className="px-4 py-2 text-fg">
                {run.kind === "re-run"
                  ? `Re-run, attempt ${run.passed_attempt}`
                  : "Another run of the same commit"}
              </td>
              <td className="px-4 py-2 text-slow-text">
                {run.jobs.join(", ")}
              </td>
              <td className="px-4 py-2 font-mono">
                <a
                  className="text-fg underline decoration-line underline-offset-4 hover:text-ink"
                  href={run.url}
                >
                  {shortSha(run.head_sha)}
                  <span className="sr-only">
                    , open the failed attempt on GitHub
                  </span>
                </a>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
