// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

import {
  editorHtmlToRichText,
  parseRichText,
  richTextToEditorHtml,
  richTextToPlainText,
} from "@/lib/rich-text";

describe("parseRichText", () => {
  it("keeps plain text backward compatible and splits it into paragraphs", () => {
    expect(parseRichText("Ligne 1\nLigne 2")).toEqual([
      {
        type: "paragraph",
        alignment: "left",
        runs: [{ text: "Ligne 1", bold: false, italic: false, underline: false }],
      },
      {
        type: "paragraph",
        alignment: "left",
        runs: [{ text: "Ligne 2", bold: false, italic: false, underline: false }],
      },
    ]);
  });

  it("parses inline formatting and paragraph alignment", () => {
    expect(
      parseRichText(
        '<p>Bonjour <b>monde</b> <i>italique</i> <u>souligné</u></p>' +
          '<p data-align="center">Centré</p>' +
          '<p style="text-align: right">Droite</p>',
      ),
    ).toEqual([
      {
        type: "paragraph",
        alignment: "left",
        runs: [
          { text: "Bonjour ", bold: false, italic: false, underline: false },
          { text: "monde", bold: true, italic: false, underline: false },
          { text: " ", bold: false, italic: false, underline: false },
          { text: "italique", bold: false, italic: true, underline: false },
          { text: " ", bold: false, italic: false, underline: false },
          { text: "souligné", bold: false, italic: false, underline: true },
        ],
      },
      {
        type: "paragraph",
        alignment: "center",
        runs: [{ text: "Centré", bold: false, italic: false, underline: false }],
      },
      {
        type: "paragraph",
        alignment: "right",
        runs: [{ text: "Droite", bold: false, italic: false, underline: false }],
      },
    ]);
  });

  it("parses unordered and ordered lists", () => {
    expect(
      parseRichText("<ul><li>Un</li><li><b>Deux</b></li></ul><ol><li>Premier</li></ol>"),
    ).toEqual([
      {
        type: "list",
        ordered: false,
        alignment: "left",
        items: [
          {
            alignment: "left",
            runs: [{ text: "Un", bold: false, italic: false, underline: false }],
          },
          {
            alignment: "left",
            runs: [{ text: "Deux", bold: true, italic: false, underline: false }],
          },
        ],
      },
      {
        type: "list",
        ordered: true,
        alignment: "left",
        items: [
          {
            alignment: "left",
            runs: [{ text: "Premier", bold: false, italic: false, underline: false }],
          },
        ],
      },
    ]);
  });

  it("drops unsafe tags, attributes and script content", () => {
    const value =
      '<p>OK</p><script>alert(1)</script><img src=x onerror=alert(1)>' +
      '<p><a href="javascript:alert(1)">lien</a></p>';
    expect(parseRichText(value)).toEqual([
      {
        type: "paragraph",
        alignment: "left",
        runs: [{ text: "OK", bold: false, italic: false, underline: false }],
      },
      {
        type: "paragraph",
        alignment: "left",
        runs: [{ text: "lien", bold: false, italic: false, underline: false }],
      },
    ]);

    const safe = richTextToEditorHtml(value);
    expect(safe).toContain("<p>OK</p>");
    expect(safe).toContain("<p>lien</p>");
    expect(safe).not.toMatch(/script|onerror|javascript:|<img|<a /i);
  });
});

describe("richTextToPlainText", () => {
  it("removes formatting and exposes list markers", () => {
    expect(
      richTextToPlainText(
        '<p>Bonjour <b>monde</b></p><ul><li>Un</li><li>Deux</li></ul><ol><li>Premier</li></ol>',
      ),
    ).toBe("Bonjour monde\n- Un\n- Deux\n1. Premier");
  });
});

describe("richTextToEditorHtml", () => {
  it("escapes plain text and keeps line breaks", () => {
    expect(richTextToEditorHtml("1 < 2 & 3\nLigne 2")).toBe(
      "<p>1 &lt; 2 &amp; 3</p><p>Ligne 2</p>",
    );
  });

  it("normalizes formatting to the canonical subset", () => {
    expect(
      richTextToEditorHtml(
        '<div style="text-align: center"><strong>Gras</strong> <em>Italique</em> ' +
          '<span style="text-decoration: underline">Souligné</span></div>',
      ),
    ).toBe(
      '<p data-align="center"><b>Gras</b> <i>Italique</i> <u>Souligné</u></p>',
    );
  });
});

describe("editorHtmlToRichText", () => {
  it("normalizes contenteditable DOM into canonical HTML", () => {
    const root = document.createElement("div");
    root.innerHTML =
      '<div style="text-align: center"><b>Bonjour</b> ' +
      '<span style="font-style: italic; text-decoration: underline">monde</span></div>' +
      "<ul><li>Un</li><li>Deux</li></ul>";

    expect(editorHtmlToRichText(root)).toBe(
      '<p data-align="center"><b>Bonjour</b> <i><u>monde</u></i></p>' +
        "<ul><li>Un</li><li>Deux</li></ul>",
    );
  });

  it("turns empty contenteditable lines into canonical empty paragraphs", () => {
    const root = document.createElement("div");
    root.innerHTML = "<div><br></div><div>Ligne</div>";
    expect(editorHtmlToRichText(root)).toBe("<p><br/></p><p>Ligne</p>");
  });
});
