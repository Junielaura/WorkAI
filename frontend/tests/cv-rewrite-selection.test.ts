import { describe, expect, it } from "vitest";
import { applyRewriteSelection } from "../lib/cv-editor-helpers";
import { emptyResumeContent } from "../lib/cv-templates";
import type { ResumeContent } from "../lib/cv-api";

function contentWithDefaults(): ResumeContent {
  return emptyResumeContent();
}

describe("applyRewriteSelection", () => {
  it("applies selected top-level and basics fields from rewritten, leaving others", () => {
    const original = contentWithDefaults();
    original.summary = "old summary";
    original.basics.headline = "old headline";
    const rewritten: ResumeContent = {
      ...original,
      summary: "new summary",
      basics: { ...original.basics, headline: "new headline" },
    };
    const result = applyRewriteSelection(original, rewritten, [
      "summary",
      "basics.headline",
    ]);
    expect(result.summary).toBe("new summary");
    expect(result.basics.headline).toBe("new headline");
    expect(result.basics.first_name).toBe(original.basics.first_name);
  });

  it("applies nested experience description and achievement index fields", () => {
    const original = contentWithDefaults();
    original.experiences = [
      {
        title: "Dev",
        company: "ACME",
        location: "",
        start_date: null,
        end_date: null,
        current: false,
        description: "old desc",
        achievements: ["old ach"],
      },
    ];
    const rewritten: ResumeContent = {
      ...original,
      experiences: [
        {
          ...original.experiences[0],
          description: "new desc",
          achievements: ["new ach"],
        },
      ],
    };
    const result = applyRewriteSelection(original, rewritten, [
      "experiences[0].description",
      "experiences[0].achievements[0]",
    ]);
    expect(result.experiences[0].description).toBe("new desc");
    expect(result.experiences[0].achievements[0]).toBe("new ach");
  });

  it("skips unknown or nonexistent field paths", () => {
    const original = contentWithDefaults();
    original.summary = "keep me";
    const result = applyRewriteSelection(original, original, [
      "unknown.path",
      "basics.missing",
      "summary.nope",
      "experiences[0].description",
    ]);
    expect(result.summary).toBe("keep me");
    expect(result.basics.headline).toBe("");
  });

  it("returns a merged copy and does not mutate the inputs", () => {
    const original = contentWithDefaults();
    original.summary = "old";
    const rewritten: ResumeContent = {
      ...original,
      summary: "new",
    };
    const result = applyRewriteSelection(original, rewritten, ["summary"]);
    expect(result).not.toBe(original);
    expect(original.summary).toBe("old");
    expect(result.summary).toBe("new");
  });

  it("returns an equal copy when nothing is selected", () => {
    const original = contentWithDefaults();
    const result = applyRewriteSelection(original, original, []);
    expect(result).toEqual(original);
  });
});
