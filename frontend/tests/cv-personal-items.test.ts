import { describe, expect, it } from "vitest";

import type { ResumeBasics } from "@/lib/cv-api";
import { resumeContactItems, resumePersonalItems } from "@/lib/cv-templates";

function basics(overrides: Partial<ResumeBasics> = {}): ResumeBasics {
  return {
    first_name: "Amina",
    last_name: "Benali",
    headline: "Data Analyst",
    email: "amina@example.com",
    phone: "",
    address: "",
    city: "",
    departement: "",
    region: "",
    country: "",
    linkedin_url: "",
    website: "",
    birth_date: null,
    birth_place: "",
    nationality: "",
    driving_license: "",
    marital_status: "",
    ...overrides,
  };
}

describe("resumePersonalItems", () => {
  it("renders the birthplace after the birth date in French", () => {
    expect(
      resumePersonalItems(
        basics({
          birth_date: "1990-05",
          birth_place: "Lyon",
          nationality: "Française",
          marital_status: "Mariée",
          driving_license: "B",
        }),
        "fr",
      ),
    ).toEqual(["Né(e) le 05/1990", "Né(e) à Lyon", "Française", "Mariée", "Permis B"]);
  });

  it("renders the birthplace in English", () => {
    expect(
      resumePersonalItems(basics({ birth_place: "Lyon" }), "en"),
    ).toContain("Born in Lyon");
  });

  it("omits a blank birthplace", () => {
    expect(resumePersonalItems(basics({ birth_place: "  " }), "fr")).toEqual([]);
  });
});


describe("resumeContactItems", () => {
  it("includes department and region in the location line", () => {
    expect(
      resumeContactItems(
        basics({
          city: "Lyon",
          departement: "Rhône",
          region: "Auvergne-Rhône-Alpes",
          country: "France",
        }),
      ),
    ).toContain("Lyon, Rhône, Auvergne-Rhône-Alpes, France");
  });

  it("omits the city when it is already part of the address", () => {
    expect(
      resumeContactItems(
        basics({
          address: "12 rue de la République, Lyon",
          city: "Lyon",
          departement: "Rhône",
        }),
      ),
    ).toContain("12 rue de la République, Lyon, Rhône");
  });
});
