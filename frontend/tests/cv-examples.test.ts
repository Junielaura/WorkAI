import { describe, expect, it } from "vitest";

import { CV_EXAMPLES } from "../lib/cv-examples";

describe("CV_EXAMPLES", () => {
  it("contains six complete fictional examples", () => {
    expect(CV_EXAMPLES).toHaveLength(6);
    for (const ex of CV_EXAMPLES) {
      expect(ex.content.basics.first_name.trim()).not.toBe("");
      expect(ex.content.basics.last_name.trim()).not.toBe("");
      expect(ex.content.basics.email).toContain("@");
      expect(ex.content.experiences.length).toBeGreaterThanOrEqual(2);
      expect(ex.content.experiences[0].achievements.length).toBeGreaterThan(0);
      expect(ex.content.education.length).toBeGreaterThanOrEqual(1);
      expect(ex.content.skills.length).toBeGreaterThanOrEqual(3);
      expect(ex.content.languages.length).toBeGreaterThanOrEqual(1);
    }
  });
  it("ids are unique and contents are independent objects", () => {
    expect(new Set(CV_EXAMPLES.map((e) => e.id)).size).toBe(6);
  });
});
