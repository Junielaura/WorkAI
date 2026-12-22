import { describe, expect, it } from "vitest";

import type { Resume } from "@/lib/cv-api";
import {
  buildCommentSectionOptions,
  resolveCvResumeId,
  toDraft,
} from "@/lib/cv-workspace";

const resume = {
  id: "r1",
  title: "CV Data",
  template_key: "classic",
  accent_color: "#2563EB",
  font_family: "helvetica",
  font_size: 10,
  line_spacing: 1.15,
  language: "fr",
  job_description: "Data Analyst",
  status: "draft",
  has_photo: false,
  content: {
    basics: {
      first_name: "Amina",
      last_name: "Benali",
      headline: "Data Analyst",
      email: "amina@example.com",
      phone: "",
      address: "",
      city: "Paris",
      region: "Île-de-France",
      departement: "Paris",
      country: "France",
      linkedin_url: "",
      website: "",
      birth_date: null,
      birth_place: "",
      nationality: "",
      driving_license: "",
      marital_status: "",
    },
    summary: "Analyse data",
    experiences: [],
    education: [],
    skills: [],
    languages: [],
    certifications: [],
    interests: [],
    custom_sections: [],
    qualities: [],
    section_order: [],
    hidden_sections: [],
  },
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-02T00:00:00Z",
} satisfies Resume;

describe("resolveCvResumeId", () => {
  const summaries = [{ id: "r1" }, { id: "r2" }];

  it("prefers the requested id when it exists", () => {
    expect(resolveCvResumeId(summaries, "r2", "r1")).toBe("r2");
  });

  it("falls back to the stored id then the first resume", () => {
    expect(resolveCvResumeId(summaries, "missing", "r2")).toBe("r2");
    expect(resolveCvResumeId(summaries, null, "missing")).toBe("r1");
    expect(resolveCvResumeId([], "r1", "r2")).toBeNull();
  });
});

describe("toDraft", () => {
  it("keeps editable fields and removes server metadata", () => {
    const draft = toDraft(resume);
    expect(draft.title).toBe("CV Data");
    expect(draft.job_description).toBe("Data Analyst");
    expect(draft.content).toBe(resume.content);
    expect("id" in draft).toBe(false);
    expect("created_at" in draft).toBe(false);
  });
});

describe("buildCommentSectionOptions", () => {
  it("provides every CV section with a French label", () => {
    const options = buildCommentSectionOptions(resume.content, "fr");
    expect(options.map((option) => option.key)).toContain("summary");
    expect(options.map((option) => option.key)).toContain("custom_sections");
    expect(options.find((option) => option.key === "experiences")?.label).toBeTruthy();
  });
});
