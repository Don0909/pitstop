import { describe, expect, it } from "vitest";
import { initials } from "./initials";

describe("initials", () => {
  it("uses one letter when the first letters differ", () => {
    expect(initials(["API", "Guide app", "Web"])).toEqual({
      API: "A",
      "Guide app": "G",
      Web: "W",
    });
  });

  it("grows the prefix when two jobs start alike", () => {
    expect(initials(["Web", "Website", "API"])).toEqual({
      Web: "Web",
      Website: "Webs",
      API: "A",
    });
  });
});
