import type { Job, Opportunity } from "../types";

export interface Segment {
  label: string;
  seconds: number;
  /** Where the segment starts, in seconds from the start of the job. */
  start: number;
  /** The step the dashboard points at: the biggest step of the slowest job. */
  bottleneck: boolean;
  /** How many steps a merged segment stands for. */
  steps: number;
}

/**
 * The steps of a job as bar segments, in the order they run. Steps shorter
 * than `minSeconds` would be slivers nobody can read or point at, so runs of
 * them merge into one segment that says how many steps it holds.
 */
export function segments(
  job: Job,
  opportunity: Opportunity | null,
  minSeconds: number,
): Segment[] {
  const out: Segment[] = [];
  let start = 0;
  let small: Segment | null = null;
  const flush = () => {
    if (small) out.push(small);
    small = null;
  };
  for (const step of job.steps) {
    const bottleneck =
      opportunity?.job === job.name && opportunity.step === step.name;
    if (step.p50 < minSeconds && !bottleneck) {
      small ??= { label: "", seconds: 0, start, bottleneck: false, steps: 0 };
      small.seconds += step.p50;
      small.steps += 1;
      small.label =
        small.steps === 1 ? step.name : `${small.steps} small steps`;
    } else {
      flush();
      out.push({
        label: step.name,
        seconds: step.p50,
        start,
        bottleneck,
        steps: 1,
      });
    }
    start += step.p50;
  }
  flush();
  return out.filter((s) => s.seconds > 0);
}

/** Round axis ticks for a domain of seconds: 0, 25, 50… or 0, 50, 100… */
export function secondTicks(max: number): number[] {
  const steps = [5, 10, 25, 50, 100, 250, 500, 1000];
  const step = steps.find((s) => max / s <= 6) ?? 1000;
  const ticks: number[] = [];
  for (let t = 0; t <= max; t += step) ticks.push(t);
  return ticks;
}
