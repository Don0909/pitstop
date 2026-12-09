import type { Week } from "../types";

const W = 72;
const H = 24;

/** The weekly typical wait as a tiny line; the numbers are on the repository page. */
export function Sparkline({ weeks }: { weeks: Week[] }) {
  if (weeks.length < 2) return null;
  const max = Math.max(...weeks.map((w) => w.p50));
  const min = Math.min(...weeks.map((w) => w.p50));
  const range = max - min || 1;
  const points = weeks.map((w, i) => [
    (i / (weeks.length - 1)) * (W - 4) + 2,
    H - 3 - ((w.p50 - min) / range) * (H - 6),
  ]);
  const last = points[points.length - 1];
  return (
    <svg width={W} height={H} aria-hidden="true" className="shrink-0">
      <polyline
        points={points.map((p) => p.join(",")).join(" ")}
        fill="none"
        stroke="var(--fg)"
        strokeWidth={1.5}
      />
      <circle cx={last[0]} cy={last[1]} r={2.5} fill="var(--ink)" />
    </svg>
  );
}
