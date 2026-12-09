import { describe, expect, it } from "vitest";
import {
  formatChange,
  formatDate,
  formatDay,
  formatSeconds,
  formatSecondsCompact,
  formatShare,
  repoPath,
  shortSha,
} from "./format";

describe("format", () => {
  it("writes seconds, and minutes past two of them", () => {
    expect(formatSeconds(37.6)).toBe("38 s");
    expect(formatSeconds(119)).toBe("119 s");
    expect(formatSeconds(135)).toBe("2 min 15 s");
    expect(formatSeconds(180)).toBe("3 min");
  });

  it("has a compact form for cards", () => {
    expect(formatSecondsCompact(38)).toBe("38 s");
    expect(formatSecondsCompact(135)).toBe("2m 15s");
    expect(formatSecondsCompact(180)).toBe("3m");
  });

  it("writes dates in UTC, the timezone GitHub reports", () => {
    expect(formatDay("2026-12-09T23:30:00Z")).toBe("9 Dec");
    expect(formatDate("2026-12-09")).toBe("9 Dec 2026");
  });

  it("writes shares and changes", () => {
    expect(formatShare(0.316)).toBe("32%");
    expect(formatChange(1235, 794)).toBe("36% less");
    expect(formatChange(50, 60)).toBe("20% more");
    expect(formatChange(0, 5)).toBe("no change");
  });

  it("shortens commits and builds repository paths", () => {
    expect(shortSha("bf4d526abcdef")).toBe("bf4d526");
    expect(repoPath("Don0909/pitstop")).toBe("/repos/Don0909/pitstop");
  });
});
