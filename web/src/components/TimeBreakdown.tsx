import { secondTicks, segments } from "../lib/breakdown";
import {
  formatSeconds,
  formatSecondsCompact,
  formatShare,
} from "../lib/format";
import type { Job, Opportunity } from "../types";

/** Steps shorter than this share of the axis merge into one segment. */
const MIN_SHARE = 0.04;
/** Share of the axis a segment needs for its name and time, or for its time alone. */
const NAME_SHARE = 0.3;
const TIME_SHARE = 0.1;

/**
 * Where the time goes: one bar per job, as long as its typical time, split into
 * its steps. A tick marks the slow-but-normal time (p90). The same numbers are
 * in the table cells, so the bars are decoration for screen readers.
 */
export function TimeBreakdown({
  jobs,
  opportunity,
}: {
  jobs: Job[];
  opportunity: Opportunity | null;
}) {
  const max = Math.max(...jobs.map((j) => j.p90), 1) * 1.05;
  const ticks = secondTicks(max);
  const pct = (seconds: number) => `${(seconds / max) * 100}%`;

  return (
    <div>
      {/* On a phone the table scrolls sideways rather than squeezing the bars to nothing. */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[40rem] table-fixed border-collapse text-sm">
          <caption className="sr-only">
            Typical (p50) and slow (p90) time of each job, with the steps of
            each job
          </caption>
          <colgroup>
            <col className="w-36" />
            <col />
            <col className="w-16" />
            <col className="w-16" />
          </colgroup>
          <thead>
            <tr className="text-xs text-muted">
              <th scope="col" className="pb-2 text-left font-normal">
                Job
              </th>
              <th scope="col" className="pb-2 font-normal">
                <span className="sr-only">Steps</span>
                <div aria-hidden="true" className="relative h-4">
                  {ticks.map((t) => (
                    <span
                      key={t}
                      className="absolute -translate-x-1/2 font-mono"
                      style={{ left: pct(t) }}
                    >
                      {t} s
                    </span>
                  ))}
                </div>
              </th>
              <th scope="col" className="pb-2 text-right font-normal">
                p50
              </th>
              <th scope="col" className="pb-2 text-right font-normal">
                p90
              </th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => {
              const parts = segments(job, opportunity, max * MIN_SHARE);
              return (
                <tr key={job.name} className="border-t border-line">
                  <th
                    scope="row"
                    className="py-3 pr-3 text-left font-medium text-ink"
                  >
                    {job.name}
                  </th>
                  <td className="py-3">
                    <div aria-hidden="true" className="relative h-7">
                      {parts.map((part, i) => (
                        <div
                          key={`${part.label}-${part.start}`}
                          title={`${part.label}: ${formatSeconds(part.seconds)}`}
                          className={`absolute inset-y-0 flex items-center overflow-hidden rounded-sm border-r-2 border-surface px-1.5 font-mono text-xs whitespace-nowrap ${
                            part.bottleneck ? "bg-slow text-canvas" : "text-fg"
                          }`}
                          style={{
                            left: pct(part.start),
                            width: pct(part.seconds),
                            background: part.bottleneck
                              ? undefined
                              : i % 2
                                ? "var(--step-b)"
                                : "var(--step-a)",
                          }}
                        >
                          {part.seconds / max >= NAME_SHARE
                            ? `${part.label} ${formatSeconds(part.seconds)}`
                            : part.seconds / max >= TIME_SHARE
                              ? formatSeconds(part.seconds)
                              : null}
                        </div>
                      ))}
                      <div
                        className="absolute -inset-y-1 w-0.5 bg-fg"
                        style={{ left: pct(job.p90) }}
                        title={`p90 ${formatSeconds(job.p90)}`}
                      />
                    </div>
                    <ul className="sr-only">
                      {parts.map((part) => (
                        <li key={`${part.label}-${part.start}`}>
                          {part.label}: {formatSeconds(part.seconds)}
                          {part.bottleneck ? " (biggest step)" : ""}
                        </li>
                      ))}
                    </ul>
                  </td>
                  <td className="py-3 text-right font-mono text-ink">
                    {formatSecondsCompact(job.p50)}
                  </td>
                  <td className="py-3 text-right font-mono text-fg">
                    {formatSecondsCompact(job.p90)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-muted">
        <span className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className="inline-block size-2.5 rounded-sm bg-slow"
          />
          Biggest step of the slowest job
        </span>
        <span className="flex items-center gap-1.5">
          <span aria-hidden="true" className="inline-block h-3 w-0.5 bg-fg" />
          p90: 9 runs in 10 finish before it
        </span>
      </div>
      {opportunity && (
        <p className="mt-4 text-sm text-slow-text">
          {opportunity.step} takes {formatShare(opportunity.share)} of the{" "}
          {opportunity.job} job ({formatSeconds(opportunity.p50)} of a typical
          run).
        </p>
      )}
    </div>
  );
}
