import { describe, expect, it } from "vitest";
import { DEFAULT_SECTION_ORDER, moveItem, resolveSectionKeys } from "../lib/cv-templates";

describe("moveItem", () => {
  it("swaps with neighbours and clamps at bounds", () => {
    expect(moveItem(["a", "b", "c"], 1, -1)).toEqual(["b", "a", "c"]);
    expect(moveItem(["a", "b", "c"], 0, -1)).toEqual(["a", "b", "c"]);
    expect(moveItem(["a", "b", "c"], 2, 1)).toEqual(["a", "b", "c"]);
    expect(moveItem(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
  });
});

describe("resolveSectionKeys", () => {
  it("defaults to canonical order", () => {
    expect(resolveSectionKeys([], [])).toEqual(DEFAULT_SECTION_ORDER);
  });
  it("applies custom order, then remainder, minus hidden and unknown", () => {
    expect(resolveSectionKeys(["skills", "inconnu", "skills"], ["education"])).toEqual([
      "skills",
      "summary",
      "experiences",
      "languages",
      "certifications",
      "interests",
      "qualities",
      "custom_sections",
    ]);
  });
});
