import { describe, expect, it } from "vitest";
import { reorderCustomSectionItems } from "../lib/cv-editor-helpers";
import type { ResumeCustomSection, ResumeCustomSectionItem } from "../lib/cv-api";

function item(title: string): ResumeCustomSectionItem {
  return { title, subtitle: "", date: "", description: "" };
}

function section(title: string, titles: string[]): ResumeCustomSection {
  return { title, items: titles.map(item) };
}

const sections: ResumeCustomSection[] = [
  section("A", ["a1", "a2", "a3"]),
  section("B", ["b1", "b2"]),
];

describe("reorderCustomSectionItems", () => {
  it("reorders the items of the target section only", () => {
    const result = reorderCustomSectionItems(sections, 0, 0, 2);
    expect(result[0].items.map((entry) => entry.title)).toEqual(["a2", "a3", "a1"]);
    expect(result[1].items.map((entry) => entry.title)).toEqual(["b1", "b2"]);
  });

  it("does not mutate the input sections", () => {
    const result = reorderCustomSectionItems(sections, 1, 0, 1);
    expect(result).not.toBe(sections);
    expect(sections[1].items.map((entry) => entry.title)).toEqual(["b1", "b2"]);
    expect(result[1].items.map((entry) => entry.title)).toEqual(["b2", "b1"]);
  });

  it("is a no-op for a missing section or invalid indexes", () => {
    expect(reorderCustomSectionItems(sections, 5, 0, 1)).toBe(sections);
    expect(reorderCustomSectionItems(sections, 0, 0, 0)).toBe(sections);
    expect(reorderCustomSectionItems(sections, 0, 9, 0)).toBe(sections);
  });
});
