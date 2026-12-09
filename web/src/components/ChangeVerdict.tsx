import { formatChange, formatDate, formatSeconds } from "../lib/format";
import type { Change } from "../types";

/** Before and after a CI change, or why it is too early to say. */
export function ChangeVerdict({ change }: { change: Change }) {
  const { before, after } = change;
  const longest = Math.max(before?.p50 ?? 0, after?.p50 ?? 0, 1);
  // Blue only for a real improvement, Raw Sienna when it got worse, neutral until it can be judged.
  const judged = change.enough && before !== null && after !== null;
  const better = judged && after.p50 <= before.p50;
  const afterColor = !judged
    ? "var(--before)"
    : better
      ? "var(--good)"
      : "var(--slow)";
  const afterText = !judged
    ? "text-fg"
    : better
      ? "text-good"
      : "text-slow-text";
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <p className="text-sm font-medium text-ink">
        {change.url ? (
          <a
            className="underline decoration-line underline-offset-4 hover:decoration-fg"
            href={change.url}
          >
            {change.label}
          </a>
        ) : (
          change.label
        )}
      </p>
      <p className="mt-0.5 text-xs text-muted">{formatDate(change.at)}</p>
      <dl className="mt-4 space-y-3 text-sm">
        {[
          {
            label: "Before",
            side: before,
            color: "var(--before)",
            text: "text-fg",
          },
          {
            label: "After",
            side: after,
            color: afterColor,
            text: afterText,
          },
        ].map(({ label, side, color, text }) => (
          <div key={label}>
            <dt className="flex justify-between text-xs text-muted">
              <span>{label}</span>
              <span>
                {side
                  ? `${side.runs} ${side.runs === 1 ? "run" : "runs"}`
                  : "no runs"}
              </span>
            </dt>
            <dd className="mt-1 flex items-center gap-3">
              <span className="h-2 flex-1 rounded-sm bg-surface-2">
                {side && (
                  <span
                    className="block h-2 rounded-sm"
                    style={{
                      width: `${(side.p50 / longest) * 100}%`,
                      background: color,
                    }}
                  />
                )}
              </span>
              <span className={`w-16 text-right font-mono ${text}`}>
                {side ? formatSeconds(side.p50) : "–"}
              </span>
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-sm">
        {judged ? (
          <span className={afterText}>
            Typical wait: {formatChange(before.p50, after.p50)}.
          </span>
        ) : (
          <span className="text-fg">
            Too early to judge: Pitstop needs {change.min_runs} runs on each
            side of the change, and there {after?.runs === 1 ? "is" : "are"}{" "}
            {after?.runs ?? 0} after it so far.
          </span>
        )}
      </p>
    </div>
  );
}
