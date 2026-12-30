import type {
  CvImportResult,
  CvSectionKey,
  ResumeContent,
  ResumeCustomSection,
} from "@/lib/cv-api";

export function buildExperiencePatch(
  description: string | undefined,
  achievements: string[] | undefined,
): { description?: string; achievements?: string[] } | null {
  const hasDescription = typeof description === "string" && description.trim() !== "";
  const hasAchievements = Array.isArray(achievements) && achievements.some((a) => a.trim() !== "");

  if (!hasDescription && !hasAchievements) {
    return null;
  }

  const patch: { description?: string; achievements?: string[] } = {};

  if (hasDescription) {
    patch.description = description;
  }

  if (hasAchievements) {
    patch.achievements = achievements
      .filter((a) => a.trim() !== "")
      .map((a) => a.trim());
  }

  return patch;
}

export type HistoryState<T> = {
  past: T[];
  present: T;
  future: T[];
};

export type DiffPart = {
  type: "same" | "added" | "removed";
  text: string;
};

const HISTORY_LIMIT = 50;

export function reorderItems<T>(items: T[], from: number, to: number): T[] {
  const next = [...items];
  if (!Number.isInteger(from) || from < 0 || from >= next.length) return next;
  const target = Math.max(0, Math.min(next.length - 1, Math.trunc(to)));
  if (from === target) return next;
  const [moved] = next.splice(from, 1);
  next.splice(target, 0, moved);
  return next;
}

export function reorderCustomSectionItems(
  sections: ResumeCustomSection[],
  sectionIndex: number,
  from: number,
  to: number,
): ResumeCustomSection[] {
  const section = sections[sectionIndex];
  if (!section || !Array.isArray(section.items)) return sections;
  const current = section.items;
  if (!Number.isInteger(from) || from < 0 || from >= current.length || from === to) {
    return sections;
  }
  const next = reorderItems(current, from, to);
  if (next === current) return sections;
  return sections.map((candidate, index) =>
    index === sectionIndex ? { ...candidate, items: next } : candidate,
  );
}

export function createHistory<T>(initial: T): HistoryState<T> {
  return { past: [], present: initial, future: [] };
}

export function pushHistory<T>(state: HistoryState<T>, next: T): HistoryState<T> {
  if (Object.is(next, state.present)) return state;
  const past = [...state.past, state.present].slice(-HISTORY_LIMIT);
  return { past, present: next, future: [] };
}

export function undoHistory<T>(state: HistoryState<T>): HistoryState<T> {
  if (state.past.length === 0) return state;
  const present = state.past[state.past.length - 1];
  return {
    past: state.past.slice(0, -1),
    present,
    future: [state.present, ...state.future],
  };
}

export function redoHistory<T>(state: HistoryState<T>): HistoryState<T> {
  if (state.future.length === 0) return state;
  const [present, ...future] = state.future;
  return {
    past: [...state.past, state.present].slice(-HISTORY_LIMIT),
    present,
    future,
  };
}

/**
 * Reorders `key` within its zone: the section is moved so that it sits at
 * the index the target section has in the zone (after removing `key`).
 * Sections outside the zone keep their positions.
 */
export function reorderSectionKey(
  order: CvSectionKey[],
  key: CvSectionKey,
  zone: readonly CvSectionKey[],
  targetKey: CvSectionKey | null,
): CvSectionKey[] {
  if (targetKey === null || targetKey === key) return order;
  const zoneKeys = order.filter((candidate) => zone.includes(candidate));
  if (!zoneKeys.includes(key)) return order;
  const remaining = zoneKeys.filter((candidate) => candidate !== key);
  const targetIndex = remaining.indexOf(targetKey);
  if (targetIndex < 0) return order;
  const nextZone = [...remaining.slice(0, targetIndex), key, ...remaining.slice(targetIndex)];
  const result: CvSectionKey[] = [];
  let cursor = 0;
  for (const candidate of order) {
    if (zone.includes(candidate)) {
      result.push(nextZone[cursor]);
      cursor += 1;
    } else {
      result.push(candidate);
    }
  }
  return result;
}

function splitLines(value: string): string[] {
  return value === "" ? [] : value.split("\n");
}

export function diffLines(before: string, after: string): DiffPart[] {
  const beforeLines = splitLines(before);
  const afterLines = splitLines(after);
  const rows = beforeLines.length;
  const cols = afterLines.length;
  const table: number[][] = Array.from({ length: rows + 1 }, () =>
    new Array<number>(cols + 1).fill(0),
  );

  for (let row = rows - 1; row >= 0; row -= 1) {
    for (let col = cols - 1; col >= 0; col -= 1) {
      table[row][col] =
        beforeLines[row] === afterLines[col]
          ? table[row + 1][col + 1] + 1
          : Math.max(table[row + 1][col], table[row][col + 1]);
    }
  }

  const parts: DiffPart[] = [];
  let row = 0;
  let col = 0;
  while (row < rows && col < cols) {
    if (beforeLines[row] === afterLines[col]) {
      parts.push({ type: "same", text: beforeLines[row] });
      row += 1;
      col += 1;
    } else if (table[row + 1][col] >= table[row][col + 1]) {
      parts.push({ type: "removed", text: beforeLines[row] });
      row += 1;
    } else {
      parts.push({ type: "added", text: afterLines[col] });
      col += 1;
    }
  }
  while (row < rows) {
    parts.push({ type: "removed", text: beforeLines[row] });
    row += 1;
  }
  while (col < cols) {
    parts.push({ type: "added", text: afterLines[col] });
    col += 1;
  }
  return parts;
}

type RewritePathStep = {
  key: string;
  index: number | null;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseRewritePath(path: string): RewritePathStep[] | null {
  const tokens = path.split(".");
  const steps: RewritePathStep[] = [];
  for (const token of tokens) {
    const match = /^([A-Za-z_][A-Za-z0-9_]*)(?:\[(\d+)\])?$/.exec(token);
    if (!match) return null;
    steps.push({ key: match[1], index: match[2] === undefined ? null : Number(match[2]) });
  }
  return steps;
}

function getRewriteValue(
  root: unknown,
  steps: RewritePathStep[],
): { found: boolean; value?: unknown } {
  let node: unknown = root;
  for (const step of steps) {
    if (Array.isArray(node)) {
      if (step.index === null || step.index >= node.length) return { found: false };
      node = node[step.index];
    } else if (isRecord(node)) {
      if (step.index !== null) {
        const array = node[step.key];
        if (!Array.isArray(array) || step.index >= array.length) return { found: false };
        node = array[step.index];
      } else {
        if (!(step.key in node)) return { found: false };
        node = node[step.key];
      }
    } else {
      return { found: false };
    }
  }
  return { found: true, value: node };
}

function setRewriteValue(
  node: unknown,
  steps: RewritePathStep[],
  value: unknown,
): boolean {
  const step = steps[0];
  if (!step) return true;
  if (Array.isArray(node)) {
    if (step.index === null || step.index >= node.length) return false;
    if (steps.length === 1) {
      node[step.index] = value;
      return true;
    }
    return setRewriteValue(node[step.index], steps.slice(1), value);
  }
  if (!isRecord(node)) return false;
  if (step.index !== null) {
    const array = node[step.key];
    if (!Array.isArray(array) || step.index >= array.length) return false;
    if (steps.length === 1) {
      array[step.index] = value;
      return true;
    }
    return setRewriteValue(array[step.index], steps.slice(1), value);
  }
  if (!(step.key in node)) return false;
  if (steps.length === 1) {
    node[step.key] = value;
    return true;
  }
  return setRewriteValue(node[step.key], steps.slice(1), value);
}

const RESUME_CONTENT_ARRAY_FIELDS = [
  "experiences",
  "education",
  "skills",
  "languages",
  "certifications",
  "interests",
  "custom_sections",
  "qualities",
  "section_order",
  "hidden_sections",
] as const;

function isValidResumeContent(value: unknown): value is ResumeContent {
  if (!isRecord(value)) return false;
  if (!isRecord(value.basics)) return false;
  if (typeof value.summary !== "string") return false;
  return RESUME_CONTENT_ARRAY_FIELDS.every((field) => Array.isArray(value[field]));
}

/**
 * Parses the LinkedIn import payload persisted in localStorage. Returns null
 * when the stored value is missing, not valid JSON, or does not contain a
 * ResumeContent object (e.g. an array or null).
 */
export function parseStoredLinkedInImport(raw: string | null): CvImportResult | null {
  if (!raw) return null;
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!isRecord(parsed) || !isValidResumeContent(parsed.content)) return null;
  return {
    content: parsed.content,
    warnings: Array.isArray(parsed.warnings)
      ? parsed.warnings.filter((item): item is string => typeof item === "string")
      : [],
    photo_base64: typeof parsed.photo_base64 === "string" ? parsed.photo_base64 : null,
    photo_extension:
      typeof parsed.photo_extension === "string" ? parsed.photo_extension : null,
  };
}

/**
 * Returns false when the keyboard event target is an editable field so the
 * browser's native Ctrl/Cmd+Z is preserved instead of being intercepted.
 */
export function shouldHandleUndoShortcut(target: unknown): boolean {
  if (!target || typeof target !== "object") return true;
  const element = target as {
    tagName?: unknown;
    isContentEditable?: unknown;
    getAttribute?: (name: string) => string | null;
  };
  if (element.isContentEditable === true) return false;
  const tagName =
    typeof element.tagName === "string" ? element.tagName.toUpperCase() : "";
  if (tagName === "INPUT" || tagName === "TEXTAREA") return false;
  if (typeof element.getAttribute === "function") {
    const editable = element.getAttribute("contenteditable");
    if (editable !== null && editable.toLowerCase() !== "false") return false;
  }
  return true;
}

/**
 * Builds a merged ResumeContent from `original`, applying only the selected
 * rewrite field paths onto their values from `rewritten`. Field paths follow
 * the grammar `<section>.<field>` or `<section>[<i>].<field>` /
 * `<section>[<i>].<field>[<j>]`, e.g. `basics.headline`,
 * `summary`, `experiences[0].description`, `experiences[0].achievements[1]`.
 * Paths that do not resolve in the original are skipped.
 */
export function applyRewriteSelection(
  original: ResumeContent,
  rewritten: ResumeContent,
  selectedFields: string[],
): ResumeContent {
  let result: ResumeContent;
  try {
    result = structuredClone(original);
  } catch {
    result = JSON.parse(JSON.stringify(original)) as ResumeContent;
  }
  for (const field of selectedFields) {
    const steps = parseRewritePath(field);
    if (!steps || steps.length === 0) continue;
    if (!getRewriteValue(result, steps).found) continue;
    const rewrittenValue = getRewriteValue(rewritten, steps);
    if (!rewrittenValue.found) continue;
    if (!setRewriteValue(result, steps, rewrittenValue.value)) continue;
  }
  return result;
}
