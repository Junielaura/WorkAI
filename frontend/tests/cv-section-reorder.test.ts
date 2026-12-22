import { describe, expect, it } from "vitest";
import { reorderSectionKey } from "../lib/cv-editor-helpers";
import type { CvSectionKey } from "../lib/cv-api";

const MAIN: CvSectionKey[] = ["summary", "experiences", "education", "skills"];

describe("reorderSectionKey", () => {
  it("moves a section within its zone to the target index", () => {
    const order: CvSectionKey[] = ["summary", "experiences", "education", "skills"];
    const result = reorderSectionKey(order, "skills", MAIN, "summary");
    expect(result).toEqual(["skills", "summary", "experiences", "education"]);
  });

  it("is a no-op when the target is missing or the section is outside the zone", () => {
    const order: CvSectionKey[] = ["summary", "experiences", "education", "skills"];
    expect(reorderSectionKey(order, "summary", MAIN, "summary")).toEqual(order);
    expect(reorderSectionKey(order, "summary", MAIN, "custom_sections" as CvSectionKey)).toEqual(order);
  });

  it("never moves a section across zones", () => {
    const order: CvSectionKey[] = ["summary", "custom_sections"];
    expect(reorderSectionKey(order, "summary", MAIN, "custom_sections")).toEqual(order);
  });
});
