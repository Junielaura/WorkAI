import { describe, expect, it } from "vitest";

import type { ResumeBasics } from "@/lib/cv-api";
import {
  OPTIONAL_BASICS_FIELDS,
  visibleOptionalBasicsFields,
} from "@/lib/cv-basics-fields";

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

describe("OPTIONAL_BASICS_FIELDS", () => {
  it("lists the optional personal fields in display order", () => {
    expect(OPTIONAL_BASICS_FIELDS.map((field) => field.key)).toEqual([
      "city",
      "departement",
      "region",
      "country",
      "linkedin_url",
      "website",
      "nationality",
      "marital_status",
      "driving_license",
      "birth_place",
    ]);
    expect(OPTIONAL_BASICS_FIELDS.find((field) => field.key === "birth_place")?.label).toBe(
      "Lieu de naissance",
    );
    expect(OPTIONAL_BASICS_FIELDS.find((field) => field.key === "driving_license")?.label).toBe(
      "Permis de conduire",
    );
    expect(OPTIONAL_BASICS_FIELDS.find((field) => field.key === "departement")?.label).toBe(
      "Département",
    );
    expect(OPTIONAL_BASICS_FIELDS.find((field) => field.key === "region")?.label).toBe(
      "Région",
    );
  });
});

describe("visibleOptionalBasicsFields", () => {
  it("shows populated optional fields without opening them", () => {
    expect(
      visibleOptionalBasicsFields(
        basics({ city: "Paris", country: "France", nationality: "Française" }),
        [],
      ),
    ).toEqual(["city", "country", "nationality"]);
  });

  it("shows opened empty fields in canonical order", () => {
    expect(
      visibleOptionalBasicsFields(basics(), ["birth_place", "website", "city"]),
    ).toEqual(["city", "website", "birth_place"]);
  });

  it("treats whitespace-only values as empty and hides unopened empty fields", () => {
    expect(
      visibleOptionalBasicsFields(
        basics({ city: "   ", website: "\t", linkedin_url: "linkedin.com/in/amina" }),
        [],
      ),
    ).toEqual(["linkedin_url"]);
  });

  it("keeps a field visible when it is both populated and opened", () => {
    expect(
      visibleOptionalBasicsFields(basics({ website: "amina.dev" }), ["website"]),
    ).toEqual(["website"]);
  });
});
