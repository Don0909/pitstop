import { describe, expect, it } from "vitest";
import type { Job } from "../types";
import { secondTicks, segments } from "./breakdown";

const guide: Job = {
  name: "Guide app",
  p50: 77,
  p90: 94,
  max: 100,
  samples: 12,
  failures: 0,
  steps: [
    { name: "Set up", p50: 1 },
    { name: "checkout", p50: 1 },
    { name: "setup-node", p50: 3 },
    { name: "npm ci", p50: 21 },
    { name: "npm run lint", p50: 2 },
    { name: "npm run test", p50: 17.5 },
    { name: "npm run build:web", p50: 24.5 },
    { name: "Clean up", p50: 0 },
  ],
};
const opportunity = {
  job: "Guide app",
  step: "npm run build:web",
  p50: 24.5,
  share: 0.32,
};

describe("segments", () => {
  it("keeps big steps and merges runs of small ones", () => {
    const result = segments(guide, opportunity, 4);
    expect(result.map((s) => s.label)).toEqual([
      "3 small steps",
      "npm ci",
      "npm run lint",
      "npm run test",
      "npm run build:web",
    ]);
    expect(result[0]).toMatchObject({ seconds: 5, start: 0, steps: 3 });
    expect(result[1].start).toBe(5);
  });

  it("marks only the bottleneck step of the slowest job", () => {
    const result = segments(guide, opportunity, 4);
    expect(result.filter((s) => s.bottleneck).map((s) => s.label)).toEqual([
      "npm run build:web",
    ]);
    expect(
      segments({ ...guide, name: "Web" }, opportunity, 4).some(
        (s) => s.bottleneck,
      ),
    ).toBe(false);
  });

  it("never drops a small bottleneck into the merged segment", () => {
    const tiny = { ...opportunity, step: "npm run lint" };
    expect(segments(guide, tiny, 4).find((s) => s.bottleneck)?.label).toBe(
      "npm run lint",
    );
  });
});

describe("secondTicks", () => {
  it("picks round steps", () => {
    expect(secondTicks(94)).toEqual([0, 25, 50, 75]);
    expect(secondTicks(171)).toEqual([0, 50, 100, 150]);
    expect(secondTicks(20)).toEqual([0, 5, 10, 15, 20]);
  });
});
