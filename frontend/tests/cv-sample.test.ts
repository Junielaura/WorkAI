import { describe, expect, it } from "vitest";

import { SAMPLE_RESUME_CONTENT } from "../lib/cv-sample";

describe("SAMPLE_RESUME_CONTENT", () => {
  it("covers every section so thumbnails look like real resumes", () => {
    expect(SAMPLE_RESUME_CONTENT.basics.first_name).toBeTruthy();
    expect(SAMPLE_RESUME_CONTENT.basics.last_name).toBeTruthy();
    expect(SAMPLE_RESUME_CONTENT.basics.headline).toBeTruthy();
    expect(SAMPLE_RESUME_CONTENT.summary.length).toBeGreaterThan(20);
    expect(SAMPLE_RESUME_CONTENT.experiences.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.experiences[0].achievements.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.education.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.skills.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.languages.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.interests.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.qualities.length).toBeGreaterThan(0);
  });
});
