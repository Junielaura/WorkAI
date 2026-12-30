import { describe, expect, it } from "vitest";
import {
  createHistory,
  pushHistory,
  redoHistory,
  shouldHandleUndoShortcut,
  undoHistory,
} from "../lib/cv-editor-helpers";

type Draft = { title: string };

describe("historique d'édition", () => {
  it("réinitialise avec une baseline non nulle quand un CV est chargé", () => {
    const loaded: Draft = { title: "CV chargé" };
    const history = createHistory<Draft | null>(loaded);

    expect(history.present).toBe(loaded);
    expect(history.past).toEqual([]);
    expect(history.future).toEqual([]);
  });

  it("ne peut pas annuler au-delà de la baseline chargée", () => {
    const loaded: Draft = { title: "CV chargé" };
    const history = createHistory<Draft | null>(loaded);

    expect(undoHistory(history)).toBe(history);
  });

  it("accepte une baseline nulle quand aucun CV n'est chargé", () => {
    const history = createHistory<Draft | null>(null);
    expect(history.present).toBeNull();
  });

  it("annule et rétablit les modifications sans perdre la baseline", () => {
    const loaded: Draft = { title: "v1" };
    const baseline = createHistory<Draft | null>(loaded);
    const edited = pushHistory(baseline, { title: "v2" });

    const undone = undoHistory(edited);
    expect(undone.present).toEqual({ title: "v1" });

    const redone = redoHistory(undone);
    expect(redone.present).toEqual({ title: "v2" });
  });

  it("réinitialiser l'historique purge les états du CV précédent", () => {
    const previous: Draft = { title: "ancien" };
    let history = createHistory<Draft | null>(previous);
    history = pushHistory(history, { title: "ancien modifié" });

    const next: Draft = { title: "nouveau CV" };
    const reset = createHistory<Draft | null>(next);

    expect(reset.present).toEqual({ title: "nouveau CV" });
    expect(reset.past).toEqual([]);
    expect(reset.future).toEqual([]);
    expect(undoHistory(reset).present).toEqual({ title: "nouveau CV" });
  });
});

describe("shouldHandleUndoShortcut", () => {
  it("laisse le navigateur gérer l'undo dans un input", () => {
    expect(shouldHandleUndoShortcut({ tagName: "INPUT" })).toBe(false);
  });

  it("laisse le navigateur gérer l'undo dans un textarea", () => {
    expect(shouldHandleUndoShortcut({ tagName: "TEXTAREA" })).toBe(false);
  });

  it("laisse le navigateur gérer l'undo dans un element contentEditable", () => {
    expect(
      shouldHandleUndoShortcut({ tagName: "DIV", isContentEditable: true }),
    ).toBe(false);
    expect(
      shouldHandleUndoShortcut({
        tagName: "DIV",
        isContentEditable: false,
        getAttribute: (name: string) => (name === "contenteditable" ? "true" : null),
      }),
    ).toBe(false);
  });

  it("gère lui-même l'undo hors des champs éditables", () => {
    expect(shouldHandleUndoShortcut({ tagName: "DIV", isContentEditable: false })).toBe(true);
    expect(shouldHandleUndoShortcut({ tagName: "BODY" })).toBe(true);
    expect(shouldHandleUndoShortcut(null)).toBe(true);
  });
});
