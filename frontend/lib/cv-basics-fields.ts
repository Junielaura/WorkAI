import type { ResumeBasics } from "@/lib/cv-api";

export const OPTIONAL_BASICS_FIELDS = [
  { key: "city", label: "Ville", placeholder: "" },
  { key: "departement", label: "Département", placeholder: "" },
  { key: "region", label: "Région", placeholder: "" },
  { key: "country", label: "Pays", placeholder: "" },
  { key: "linkedin_url", label: "LinkedIn", placeholder: "linkedin.com/in/..." },
  { key: "website", label: "Site web", placeholder: "" },
  { key: "nationality", label: "Nationalité", placeholder: "" },
  {
    key: "marital_status",
    label: "Situation matrimoniale",
    placeholder: "Marié(e), célibataire…",
  },
  { key: "driving_license", label: "Permis de conduire", placeholder: "Permis B" },
  { key: "birth_place", label: "Lieu de naissance", placeholder: "" },
] as const;

export type OptionalBasicsField =
  (typeof OPTIONAL_BASICS_FIELDS)[number]["key"];

export function visibleOptionalBasicsFields(
  basics: ResumeBasics,
  openedFields: readonly OptionalBasicsField[],
): OptionalBasicsField[] {
  const opened = new Set(openedFields);
  return OPTIONAL_BASICS_FIELDS.filter(
    ({ key }) => (basics[key] ?? "").trim().length > 0 || opened.has(key),
  ).map(({ key }) => key);
}
