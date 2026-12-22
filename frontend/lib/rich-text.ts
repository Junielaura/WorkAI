export type RichTextAlignment = "left" | "center" | "right" | "justify";

export type RichTextRun = {
  text: string;
  bold: boolean;
  italic: boolean;
  underline: boolean;
};

export type RichTextParagraph = {
  type: "paragraph";
  alignment: RichTextAlignment;
  runs: RichTextRun[];
};

export type RichTextListItem = {
  alignment: RichTextAlignment;
  runs: RichTextRun[];
};

export type RichTextList = {
  type: "list";
  ordered: boolean;
  alignment: RichTextAlignment;
  items: RichTextListItem[];
};

export type RichTextBlock = RichTextParagraph | RichTextList;

const ALIGNMENTS = new Set<RichTextAlignment>(["left", "center", "right", "justify"]);
const RICH_TAG_RE = /<\/?(?:p|div|br|b|strong|i|em|u|ul|ol|li)(?:\s[^>]*)?\/?>/i;
const TOKEN_RE = /<!--[\s\S]*?-->|<\/?([a-zA-Z][\w:-]*)([^>]*)>|([^<]+)|</g;
const SKIP_CONTENT_TAGS = new Set(["script", "style", "template", "noscript", "iframe"]);

const EMPTY_STATE = { bold: false, italic: false, underline: false };

function isAlignment(value: string | null | undefined): value is RichTextAlignment {
  return Boolean(value && ALIGNMENTS.has(value.toLowerCase() as RichTextAlignment));
}

function alignmentFromAttributes(attrs: string): RichTextAlignment | null {
  const direct = /(?:^|\s)(?:data-align|align)\s*=\s*["']?(left|center|right|justify)\b/i.exec(attrs);
  if (direct) return direct[1].toLowerCase() as RichTextAlignment;
  const style = /text-align\s*:\s*(left|center|right|justify)\b/i.exec(attrs);
  if (style) return style[1].toLowerCase() as RichTextAlignment;
  return null;
}

function decodeEntities(text: string): string {
  return text.replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (entity, code: string) => {
    const lower = code.toLowerCase();
    if (lower === "amp") return "&";
    if (lower === "lt") return "<";
    if (lower === "gt") return ">";
    if (lower === "quot") return '"';
    if (lower === "apos") return "'";
    if (lower === "nbsp") return "\u00a0";
    if (lower.startsWith("#x")) {
      const parsed = Number.parseInt(lower.slice(2), 16);
      return Number.isFinite(parsed) ? String.fromCodePoint(parsed) : entity;
    }
    if (lower.startsWith("#")) {
      const parsed = Number.parseInt(lower.slice(1), 10);
      return Number.isFinite(parsed) ? String.fromCodePoint(parsed) : entity;
    }
    return entity;
  });
}

function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function appendRun(
  runs: RichTextRun[],
  text: string,
  state: { bold: boolean; italic: boolean; underline: boolean },
): void {
  if (!text) return;
  const last = runs[runs.length - 1];
  if (
    last &&
    last.bold === state.bold &&
    last.italic === state.italic &&
    last.underline === state.underline
  ) {
    last.text += text;
    return;
  }
  runs.push({
    text,
    bold: state.bold,
    italic: state.italic,
    underline: state.underline,
  });
}

function parsePlainText(value: string): RichTextBlock[] {
  if (!value) return [];
  return value.split(/\r?\n/).map((line) => ({
    type: "paragraph" as const,
    alignment: "left" as const,
    runs: line ? [{ text: line, ...EMPTY_STATE }] : [],
  }));
}

export function parseRichText(value: string): RichTextBlock[] {
  if (!value) return [];
  if (!RICH_TAG_RE.test(value)) return parsePlainText(value);

  const blocks: RichTextBlock[] = [];
  let paragraph: RichTextParagraph | null = null;
  let list: RichTextList | null = null;
  let listItem: RichTextListItem | null = null;
  let suppressedTag: string | null = null;
  const depth = { bold: 0, italic: 0, underline: 0 };
  const inlineStack: Array<{
    tag: string;
    bold: boolean;
    italic: boolean;
    underline: boolean;
  }> = [];

  const currentState = () => ({
    bold: depth.bold > 0,
    italic: depth.italic > 0,
    underline: depth.underline > 0,
  });

  const openInline = (tag: string, attrs: string) => {
    const flags = {
      bold:
        tag === "b" ||
        tag === "strong" ||
        /font-weight\s*:\s*(bold|bolder|[6-9]00)\b/i.test(attrs),
      italic:
        tag === "i" ||
        tag === "em" ||
        /font-style\s*:\s*(italic|oblique)\b/i.test(attrs),
      underline:
        tag === "u" || /text-decoration(?:-line)?\s*:[^;]*underline/i.test(attrs),
    };
    if (!flags.bold && !flags.italic && !flags.underline) return;
    inlineStack.push({ tag, ...flags });
    if (flags.bold) depth.bold += 1;
    if (flags.italic) depth.italic += 1;
    if (flags.underline) depth.underline += 1;
  };

  const closeInline = (tag: string) => {
    let index = -1;
    for (let i = inlineStack.length - 1; i >= 0; i -= 1) {
      if (inlineStack[i].tag === tag) {
        index = i;
        break;
      }
    }
    if (index === -1) return;
    const [entry] = inlineStack.splice(index, 1);
    if (entry.bold) depth.bold = Math.max(0, depth.bold - 1);
    if (entry.italic) depth.italic = Math.max(0, depth.italic - 1);
    if (entry.underline) depth.underline = Math.max(0, depth.underline - 1);
  };

  const ensureParagraph = (alignment: RichTextAlignment = "left") => {
    if (!paragraph) paragraph = { type: "paragraph", alignment, runs: [] };
    return paragraph;
  };

  const flushParagraph = () => {
    if (paragraph) {
      blocks.push(paragraph);
      paragraph = null;
    }
  };

  const flushListItem = () => {
    if (list && listItem) {
      list.items.push(listItem);
      listItem = null;
    }
  };

  const flushList = () => {
    flushListItem();
    if (list) {
      if (list.items.length > 0) blocks.push(list);
      list = null;
    }
  };

  const appendText = (text: string, preserveWhitespace: boolean) => {
    if (!text) return;
    if (list) {
      if (!preserveWhitespace && !text.trim() && !listItem) return;
      if (!listItem) listItem = { alignment: list.alignment, runs: [] };
      appendRun(listItem.runs, text, currentState());
      return;
    }
    if (!paragraph && !preserveWhitespace && !text.trim()) return;
    appendRun(ensureParagraph().runs, text, currentState());
  };

  let match: RegExpExecArray | null;
  TOKEN_RE.lastIndex = 0;
  while ((match = TOKEN_RE.exec(value)) !== null) {
    const token = match[0];
    if (token.startsWith("<!--")) continue;
    const tag = match[1]?.toLowerCase();
    if (!tag) {
      if (match[3] !== undefined) {
        if (!suppressedTag) appendText(decodeEntities(match[3]), Boolean(paragraph || list));
      } else if (!suppressedTag && token === "<") {
        appendText("<", Boolean(paragraph || list));
      }
      continue;
    }

    const closing = token.startsWith("</");
    if (suppressedTag) {
      if (closing && tag === suppressedTag) suppressedTag = null;
      continue;
    }
    if (!closing && SKIP_CONTENT_TAGS.has(tag)) {
      suppressedTag = tag;
      continue;
    }

    if (tag === "br") {
      appendText("\n", true);
      continue;
    }
    if (tag === "ul" || tag === "ol") {
      if (closing) {
        if (list) flushList();
      } else if (!list) {
        flushParagraph();
        list = {
          type: "list",
          ordered: tag === "ol",
          alignment: alignmentFromAttributes(match[2] ?? "") ?? "left",
          items: [],
        };
      }
      continue;
    }
    if (tag === "li") {
      if (!list) continue;
      if (closing) {
        flushListItem();
      } else {
        flushListItem();
        listItem = {
          alignment: alignmentFromAttributes(match[2] ?? "") ?? list.alignment,
          runs: [],
        };
      }
      continue;
    }
    if (tag === "p" || tag === "div") {
      if (list) continue;
      if (closing) {
        flushParagraph();
      } else {
        flushParagraph();
        paragraph = {
          type: "paragraph",
          alignment: alignmentFromAttributes(match[2] ?? "") ?? "left",
          runs: [],
        };
      }
      continue;
    }
    if (closing) {
      closeInline(tag);
    } else {
      openInline(tag, match[2] ?? "");
    }
  }

  if (list) flushList();
  flushParagraph();
  return blocks;
}

function serializeRuns(runs: RichTextRun[]): string {
  return runs
    .map((run) => {
      const inner = run.text
        .split("\n")
        .map(escapeHtml)
        .join("<br/>");
      let wrapped = inner;
      if (run.underline) wrapped = `<u>${wrapped}</u>`;
      if (run.italic) wrapped = `<i>${wrapped}</i>`;
      if (run.bold) wrapped = `<b>${wrapped}</b>`;
      return wrapped;
    })
    .join("");
}

function alignmentAttribute(alignment: RichTextAlignment): string {
  return alignment === "left" ? "" : ` data-align="${alignment}"`;
}

export function serializeRichText(blocks: RichTextBlock[]): string {
  return blocks
    .map((block) => {
      if (block.type === "paragraph") {
        const inner = serializeRuns(block.runs) || "<br/>";
        return `<p${alignmentAttribute(block.alignment)}>${inner}</p>`;
      }
      if (block.items.length === 0) return "";
      const tag = block.ordered ? "ol" : "ul";
      const items = block.items
        .map((item) => {
          const itemAlignment =
            item.alignment === block.alignment
              ? ""
              : ` data-align="${item.alignment}"`;
          const inner = serializeRuns(item.runs) || "<br/>";
          return `<li${itemAlignment}>${inner}</li>`;
        })
        .join("");
      return `<${tag}${alignmentAttribute(block.alignment)}>${items}</${tag}>`;
    })
    .join("");
}

export function richTextToEditorHtml(value: string): string {
  if (!value) return "";
  return serializeRichText(parseRichText(value));
}

export function richTextToPlainText(value: string): string {
  const blocks = parseRichText(value);
  return blocks
    .map((block) => {
      if (block.type === "paragraph") {
        return block.runs.map((run) => run.text).join("");
      }
      return block.items
        .map((item, index) => {
          const marker = block.ordered ? `${index + 1}.` : "-";
          const text = item.runs.map((run) => run.text).join("");
          return `${marker}${text ? ` ${text}` : ""}`;
        })
        .join("\n");
    })
    .join("\n");
}

function domAlignment(element: Element): RichTextAlignment | null {
  const dataAlign = element.getAttribute("data-align") ?? element.getAttribute("align");
  if (isAlignment(dataAlign)) return dataAlign.toLowerCase() as RichTextAlignment;
  const styleText = element.getAttribute("style") ?? "";
  const match = /text-align\s*:\s*(left|center|right|justify)\b/i.exec(styleText);
  if (match) return match[1].toLowerCase() as RichTextAlignment;
  return null;
}

function styleDeclares(element: Element, property: string, pattern: RegExp): boolean {
  const styleText = element.getAttribute("style") ?? "";
  const match = new RegExp(`${property}\\s*:\\s*([^;]+)`, "i").exec(styleText);
  return Boolean(match && pattern.test(match[1]));
}

function inlineStateForElement(
  tag: string,
  element: Element,
  parent: { bold: boolean; italic: boolean; underline: boolean },
) {
  const boldWeight =
    /^(bold|bolder|[6-9]00)$/i.test(
      (/font-weight\s*:\s*([^;]+)/i.exec(element.getAttribute("style") ?? "")?.[1] ?? "").trim(),
    ) || styleDeclares(element, "font-weight", /^(bold|bolder|[6-9]00)$/i);
  const italicStyle =
    /italic|oblique/i.test(element.getAttribute("style") ?? "") &&
    styleDeclares(element, "font-style", /italic|oblique/i);
  return {
    bold: parent.bold || tag === "b" || tag === "strong" || boldWeight,
    italic: parent.italic || tag === "i" || tag === "em" || italicStyle,
    underline:
      parent.underline ||
      tag === "u" ||
      styleDeclares(element, "text-decoration", /underline/i) ||
      styleDeclares(element, "text-decoration-line", /underline/i),
  };
}

function collectInlineChildren(
  parent: Node,
  state: { bold: boolean; italic: boolean; underline: boolean },
  runs: RichTextRun[],
): void {
  for (const child of Array.from(parent.childNodes)) {
    if (child.nodeType === 3) {
      appendRun(runs, child.textContent ?? "", state);
      continue;
    }
    if (child.nodeType !== 1) continue;
    const element = child as Element;
    const tag = element.tagName.toLowerCase();
    if (SKIP_CONTENT_TAGS.has(tag)) continue;
    if (tag === "br") {
      appendRun(runs, "\n", state);
      continue;
    }
    const nextState = inlineStateForElement(tag, element, state);
    if ((tag === "p" || tag === "div") && runs.length > 0) {
      appendRun(runs, "\n", state);
    }
    collectInlineChildren(element, nextState, runs);
  }
}

function convertListElement(
  element: Element,
  inheritedAlignment: RichTextAlignment,
): RichTextList[] {
  const tag = element.tagName.toLowerCase();
  const list: RichTextList = {
    type: "list",
    ordered: tag === "ol",
    alignment: domAlignment(element) ?? inheritedAlignment,
    items: [],
  };
  for (const child of Array.from(element.children)) {
    if (child.tagName.toLowerCase() !== "li") continue;
    const runs: RichTextRun[] = [];
    collectInlineChildren(child, EMPTY_STATE, runs);
    list.items.push({
      alignment: domAlignment(child) ?? list.alignment,
      runs,
    });
  }
  return list.items.length > 0 ? [list] : [];
}

function convertDomNodes(
  nodes: Node[],
  inheritedAlignment: RichTextAlignment,
): RichTextBlock[] {
  const blocks: RichTextBlock[] = [];
  let paragraph: RichTextParagraph | null = null;

  const flushParagraph = () => {
    if (paragraph) {
      blocks.push(paragraph);
      paragraph = null;
    }
  };
  const ensureParagraph = () => {
    if (!paragraph) {
      paragraph = { type: "paragraph", alignment: inheritedAlignment, runs: [] };
    }
    return paragraph;
  };

  for (const node of nodes) {
    if (node.nodeType === 3) {
      const text = node.textContent ?? "";
      if (!paragraph && !text.trim()) continue;
      appendRun(ensureParagraph().runs, text, EMPTY_STATE);
      continue;
    }
    if (node.nodeType !== 1) continue;
    const element = node as Element;
    const tag = element.tagName.toLowerCase();
    if (SKIP_CONTENT_TAGS.has(tag)) continue;
    if (tag === "br") {
      appendRun(ensureParagraph().runs, "\n", EMPTY_STATE);
      continue;
    }
    if (tag === "ul" || tag === "ol") {
      flushParagraph();
      blocks.push(...convertListElement(element, inheritedAlignment));
      continue;
    }
    if (tag === "p" || tag === "div") {
      flushParagraph();
      const alignment = domAlignment(element) ?? inheritedAlignment;
      const childBlocks = convertDomNodes(Array.from(element.childNodes), alignment);
      if (childBlocks.length === 0) {
        blocks.push({ type: "paragraph", alignment, runs: [] });
      } else {
        blocks.push(...childBlocks);
      }
      continue;
    }
    ensureParagraph();
    const state = inlineStateForElement(tag, element, EMPTY_STATE);
    collectInlineChildren(element, state, ensureParagraph().runs);
  }

  flushParagraph();
  return blocks;
}

export function editorHtmlToRichText(root: Node): string {
  return serializeRichText(convertDomNodes(Array.from(root.childNodes), "left"));
}
