import { describe, expect, it } from "vitest";
import { isShareActive, shareUrl } from "../lib/cv-share-helpers";

describe("isShareActive", () => {
  it("est actif seulement quand enabled et token sont présents", () => {
    expect(isShareActive({ enabled: true, token: "abc" })).toBe(true);
  });

  it("est inactif quand le partage est désactivé avec token null", () => {
    expect(isShareActive({ enabled: false, token: null })).toBe(false);
  });

  it("est inactif quand enabled est vrai mais le token est nul", () => {
    expect(isShareActive({ enabled: true, token: null })).toBe(false);
  });

  it("est inactif quand le token est vide", () => {
    expect(isShareActive({ enabled: true, token: "" })).toBe(false);
  });

  it("est inactif pour null ou undefined", () => {
    expect(isShareActive(null)).toBe(false);
    expect(isShareActive(undefined)).toBe(false);
  });
});

describe("shareUrl", () => {
  it("construit l'URL publique à partir de l'origine et du token", () => {
    expect(shareUrl("https://smartwork.ai", "tok123")).toBe(
      "https://smartwork.ai/cv/public/tok123",
    );
  });

  it("renvoie null sans token", () => {
    expect(shareUrl("https://smartwork.ai", null)).toBeNull();
    expect(shareUrl("https://smartwork.ai", "")).toBeNull();
  });
});
