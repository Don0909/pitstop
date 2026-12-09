import { scaleLinear, scaleUtc } from "d3-scale";
import { line } from "d3-shape";
import { useElementWidth } from "../hooks/useElementWidth";
import { formatDay, formatSeconds, formatSecondsCompact } from "../lib/format";
import type { Change, Week } from "../types";

const HEIGHT = 200;
const MARGIN = { top: 24, right: 16, bottom: 28, left: 44 };
const DAY_MS = 86_400_000;

/** Typical (p50) wait per week, with a marker for every CI change. */
export function WaitTrend({
  weeks,
  changes,
}: {
  weeks: Week[];
  changes: Change[];
}) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  if (weeks.length === 0) return null;

  const points = weeks.map((w) => ({
    ...w,
    date: new Date(`${w.week}T00:00:00Z`),
  }));
  const first = points[0].date.getTime();
  // The axis runs to the end of the last week, and past any change marked later.
  const end = Math.max(
    points[points.length - 1].date.getTime() + 7 * DAY_MS,
    ...changes.map((c) => new Date(c.at).getTime() + DAY_MS),
  );
  // Room on the left so the first point and its label clear the axis.
  const pad = Math.max((end - first) * 0.08, 2 * DAY_MS);
  const x = scaleUtc()
    .domain([new Date(first - pad), new Date(end)])
    .range([MARGIN.left, width - MARGIN.right]);
  const top = Math.max(...points.map((p) => p.p50)) * 1.2;
  const y = scaleLinear()
    .domain([0, top])
    .nice(4)
    .range([HEIGHT - MARGIN.bottom, MARGIN.top]);
  const path = line<(typeof points)[number]>()
    .x((p) => x(p.date))
    .y((p) => y(p.p50))(points);

  return (
    <figure ref={ref} className="m-0">
      <svg
        width={width}
        height={HEIGHT}
        role="img"
        aria-label={`Typical wait per week: ${points
          .map((p) => `week of ${formatDay(p.week)}, ${formatSeconds(p.p50)}`)
          .join("; ")}.`}
      >
        {y.ticks(4).map((t) => (
          <g key={t}>
            <line
              x1={MARGIN.left}
              x2={width - MARGIN.right}
              y1={y(t)}
              y2={y(t)}
              stroke="var(--line)"
            />
            <text
              x={MARGIN.left - 8}
              y={y(t)}
              dy="0.32em"
              textAnchor="end"
              fill="var(--muted)"
              fontSize={11}
              fontFamily="var(--font-mono)"
            >
              {t}s
            </text>
          </g>
        ))}
        {changes.map((c) => {
          const cx = x(new Date(c.at));
          return (
            <g key={c.at}>
              <line
                x1={cx}
                x2={cx}
                y1={MARGIN.top - 8}
                y2={HEIGHT - MARGIN.bottom}
                stroke="var(--good)"
                strokeDasharray="4 3"
              />
              <text
                x={cx + 6}
                y={MARGIN.top - 10}
                fill="var(--good)"
                fontSize={11}
                fontFamily="var(--font-mono)"
              >
                {c.label.split(":")[0]}
              </text>
            </g>
          );
        })}
        {path && (
          <path d={path} fill="none" stroke="var(--fg)" strokeWidth={1.5} />
        )}
        {points.map((p) => (
          <g key={p.week}>
            <circle cx={x(p.date)} cy={y(p.p50)} r={3.5} fill="var(--ink)" />
            <text
              x={x(p.date)}
              y={y(p.p50) - 9}
              textAnchor="middle"
              fill="var(--ink)"
              fontSize={11}
              fontFamily="var(--font-mono)"
            >
              {formatSecondsCompact(p.p50)}
            </text>
            <text
              x={x(p.date)}
              y={HEIGHT - 8}
              textAnchor="middle"
              fill="var(--muted)"
              fontSize={11}
            >
              {formatDay(p.week)}
            </text>
          </g>
        ))}
      </svg>
      <figcaption className="mt-1 text-xs text-muted">
        Typical wait (p50) of the runs started each week, labelled by the Monday
        of the week.
      </figcaption>
    </figure>
  );
}
