import { describe, expect, it } from "vitest";
import { parseStoredLinkedInImport } from "../lib/cv-editor-helpers";
import { emptyResumeContent } from "../lib/cv-templates";

function serialized(overrides: Record<string, unknown> = {}): string {
  return JSON.stringify({
    content: emptyResumeContent(),
    warnings: ["Avertissement"],
    photo_base64: "YWJj",
    photo_extension: "png",
    ...overrides,
  });
}

describe("parseStoredLinkedInImport", () => {
  it("accepte un résultat LinkedIn valide", () => {
    const result = parseStoredLinkedInImport(serialized());
    expect(result).not.toBeNull();
    expect(result?.content).toEqual(emptyResumeContent());
    expect(result?.warnings).toEqual(["Avertissement"]);
    expect(result?.photo_base64).toBe("YWJj");
    expect(result?.photo_extension).toBe("png");
  });

  it("rejette null et chaîne vide", () => {
    expect(parseStoredLinkedInImport(null)).toBeNull();
    expect(parseStoredLinkedInImport("")).toBeNull();
  });

  it("rejette un JSON invalide", () => {
    expect(parseStoredLinkedInImport("{not valid json")).toBeNull();
  });

  it("rejette quand content est un tableau", () => {
    expect(parseStoredLinkedInImport(serialized({ content: [] }))).toBeNull();
  });

  it("rejette quand content est null ou absent", () => {
    expect(parseStoredLinkedInImport(serialized({ content: null }))).toBeNull();
    const withoutContent = JSON.stringify({ warnings: [] });
    expect(parseStoredLinkedInImport(withoutContent)).toBeNull();
  });

  it("rejette quand content n'a pas de basics objet", () => {
    const content = { ...emptyResumeContent(), basics: null };
    expect(parseStoredLinkedInImport(serialized({ content }))).toBeNull();
  });

  it("rejette quand un tableau requis de content est manquant", () => {
    const content = { ...emptyResumeContent() } as Record<string, unknown>;
    delete content.experiences;
    expect(parseStoredLinkedInImport(serialized({ content }))).toBeNull();
  });

  it("normalise les champs optionnels absents", () => {
    const result = parseStoredLinkedInImport(
      JSON.stringify({ content: emptyResumeContent() }),
    );
    expect(result).not.toBeNull();
    expect(result?.warnings).toEqual([]);
    expect(result?.photo_base64).toBeNull();
    expect(result?.photo_extension).toBeNull();
  });
});
