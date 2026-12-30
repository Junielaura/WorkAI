import { describe, expect, it } from "vitest";

import { buildExperiencePatch } from "../lib/cv-editor-helpers";

describe("buildExperiencePatch", () => {
  it("keeps only the fields provided by the AI suggestion", () => {
    expect(buildExperiencePatch("Nouvelle description", ["+20 % de conversion"])).toEqual({
      description: "Nouvelle description",
      achievements: ["+20 % de conversion"],
    });
    expect(buildExperiencePatch("Nouvelle description", undefined)).toEqual({
      description: "Nouvelle description",
    });
    expect(buildExperiencePatch(undefined, ["+20 % de conversion"])).toEqual({
      achievements: ["+20 % de conversion"],
    });
  });

  it("returns null when there is nothing to apply", () => {
    expect(buildExperiencePatch(undefined, undefined)).toBeNull();
    expect(buildExperiencePatch("", [])).toBeNull();
    expect(buildExperiencePatch("   ", ["  ", ""])).toBeNull();
  });

  it("trims and filters empty achievements without altering the description", () => {
    expect(buildExperiencePatch("  Description  ", ["  First  ", "", "Second"])).toEqual({
      description: "  Description  ",
      achievements: ["First", "Second"],
    });
  });
});
