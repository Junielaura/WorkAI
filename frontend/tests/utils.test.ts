import { describe, expect, it } from "vitest";

import { cn, formatBytes, initials } from "../lib/utils";

describe("formatBytes", () => {
  it("handles empty and invalid values", () => {
    expect(formatBytes(0)).toBe("0 o");
    expect(formatBytes(-10)).toBe("0 o");
    expect(formatBytes(Number.NaN)).toBe("0 o");
  });

  it("formats common sizes", () => {
    expect(formatBytes(512)).toBe("512 o");
    expect(formatBytes(1024)).toBe("1.0 Ko");
    expect(formatBytes(1536)).toBe("1.5 Ko");
    expect(formatBytes(1024 * 1024)).toBe("1.0 Mo");
  });
});

describe("initials", () => {
  it("uses email local part and name parts", () => {
    expect(initials("ada.lovelace@example.com")).toBe("AL");
    expect(initials("Ada Lovelace")).toBe("AL");
    expect(initials("ada@example.com")).toBe("A");
  });
});

describe("cn", () => {
  it("merges conflicting Tailwind classes", () => {
    expect(cn("px-2", "px-4")).toBe("px-4");
  });
});
