import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  createHistory,
  diffLines,
  pushHistory,
  redoHistory,
  reorderItems,
  undoHistory,
} from "../lib/cv-editor-helpers";
import { cvApi } from "../lib/cv-api";

describe("reorderItems", () => {
  it("moves an item immutably", () => {
    const source = ["a", "b", "c", "d"];
    expect(reorderItems(source, 0, 2)).toEqual(["b", "c", "a", "d"]);
    expect(source).toEqual(["a", "b", "c", "d"]);
  });

  it("clamps the destination to the array bounds", () => {
    expect(reorderItems(["a", "b", "c"], 0, 99)).toEqual(["b", "c", "a"]);
    expect(reorderItems(["a", "b", "c"], 2, -5)).toEqual(["c", "a", "b"]);
  });

  it("is a no-op on invalid or identical indexes", () => {
    expect(reorderItems(["a", "b", "c"], 5, 0)).toEqual(["a", "b", "c"]);
    expect(reorderItems(["a", "b", "c"], -1, 0)).toEqual(["a", "b", "c"]);
    expect(reorderItems(["a", "b", "c"], 1, 1)).toEqual(["a", "b", "c"]);
  });
});

describe("history", () => {
  it("undoes and redoes changes", () => {
    let state = createHistory("a");
    state = pushHistory(state, "b");
    state = pushHistory(state, "c");
    state = undoHistory(state);
    expect(state.present).toBe("b");
    state = undoHistory(state);
    expect(state.present).toBe("a");
    state = redoHistory(state);
    expect(state.present).toBe("b");
    state = redoHistory(state);
    expect(state.present).toBe("c");
  });

  it("clears the future when pushing after an undo", () => {
    let state = createHistory("a");
    state = pushHistory(state, "b");
    state = undoHistory(state);
    expect(state.future).toEqual(["b"]);
    state = pushHistory(state, "d");
    expect(state.future).toEqual([]);
    expect(state.present).toBe("d");
  });

  it("returns the same state when nothing changes", () => {
    const state = createHistory("a");
    expect(pushHistory(state, state.present)).toBe(state);
    expect(undoHistory(state)).toBe(state);
    expect(redoHistory(state)).toBe(state);
  });

  it("caps the past at 50 entries", () => {
    let state = createHistory(0);
    for (let index = 1; index <= 60; index += 1) {
      state = pushHistory(state, index);
    }
    expect(state.present).toBe(60);
    expect(state.past).toHaveLength(50);
    for (let index = 0; index < 50; index += 1) {
      state = undoHistory(state);
    }
    expect(state.present).toBe(10);
    expect(undoHistory(state)).toBe(state);
  });
});

describe("diffLines", () => {
  it("marks unchanged lines as same", () => {
    expect(diffLines("a\nb", "a\nb")).toEqual([
      { type: "same", text: "a" },
      { type: "same", text: "b" },
    ]);
  });

  it("marks added lines", () => {
    expect(diffLines("a\nb", "a\nb\nc")).toEqual([
      { type: "same", text: "a" },
      { type: "same", text: "b" },
      { type: "added", text: "c" },
    ]);
  });

  it("marks removed lines", () => {
    expect(diffLines("a\nb\nc", "a\nc")).toEqual([
      { type: "same", text: "a" },
      { type: "removed", text: "b" },
      { type: "same", text: "c" },
    ]);
  });

  it("marks replaced lines as removed then added", () => {
    expect(diffLines("a\nb\nc", "a\nx\nc")).toEqual([
      { type: "same", text: "a" },
      { type: "removed", text: "b" },
      { type: "added", text: "x" },
      { type: "same", text: "c" },
    ]);
  });

  it("handles empty input", () => {
    expect(diffLines("", "")).toEqual([]);
    expect(diffLines("", "a")).toEqual([{ type: "added", text: "a" }]);
    expect(diffLines("a", "")).toEqual([{ type: "removed", text: "a" }]);
  });
});

function jsonResponse(data: unknown, status = 200): Response {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: async () => (data === undefined ? "" : JSON.stringify(data)),
    blob: async () => new Blob([JSON.stringify(data)]),
  } as unknown as Response;
}

describe("cvApi intelligence endpoints", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn(async () => jsonResponse({}));
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  function lastCall() {
    const [url, init] = fetchMock.mock.calls.at(-1) as [string, RequestInit];
    return { url, init };
  }

  it("analyzes, rewrites and coaches", async () => {
    await cvApi.analyze({ content: {} as never });
    expect(lastCall()).toMatchObject({ url: expect.stringContaining("/api/v1/cv/analysis") });
    expect(lastCall().init.method).toBe("POST");

    await cvApi.rewrite("r1", { job_description: "jd" });
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/rewrite");
    expect(lastCall().init.method).toBe("POST");

    await cvApi.coach({ messages: [] });
    expect(lastCall().url).toContain("/api/v1/cv/ai/coach");
    expect(lastCall().init.method).toBe("POST");
  });

  it("handles version lifecycle", async () => {
    await cvApi.listVersions("r1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/versions");
    expect(lastCall().init.method).toBe("GET");

    await cvApi.createVersion("r1", "label");
    expect(lastCall().init.method).toBe("POST");
    expect(lastCall().init.body).toBe(JSON.stringify({ label: "label" }));

    await cvApi.getVersion("r1", "v1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/versions/v1");

    await cvApi.restoreVersion("r1", "v1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/versions/v1/restore");
    expect(lastCall().init.method).toBe("POST");

    await cvApi.deleteVersion("r1", "v1");
    expect(lastCall().init.method).toBe("DELETE");
  });

  it("handles share lifecycle and public access", async () => {
    await cvApi.getShare("r1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/share");
    expect(lastCall().init.method).toBe("GET");

    await cvApi.enableShare("r1");
    expect(lastCall().init.method).toBe("POST");

    await cvApi.disableShare("r1");
    expect(lastCall().init.method).toBe("DELETE");

    await cvApi.publicResume("tok");
    expect(lastCall().url).toContain("/api/v1/cv/public/tok");
    const headers = lastCall().init.headers as Record<string, string>;
    expect(headers.Authorization).toBeUndefined();

    await cvApi.publicResumePhotoBlob("tok");
    expect(lastCall().url).toContain("/api/v1/cv/public/tok/photo");
  });

  it("handles comments", async () => {
    await cvApi.listComments("r1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/comments");

    await cvApi.createComment("r1", { section_key: "summary", body: "hi" });
    expect(lastCall().init.method).toBe("POST");

    await cvApi.updateComment("c1", { resolved: true });
    expect(lastCall().url).toContain("/api/v1/cv/comments/c1");
    expect(lastCall().init.method).toBe("PATCH");

    await cvApi.deleteComment("c1");
    expect(lastCall().init.method).toBe("DELETE");
  });

  it("handles collaborators", async () => {
    await cvApi.listCollaborators("r1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/collaborators");

    await cvApi.addCollaborator("r1", { email: "a@b.c", role: "viewer" });
    expect(lastCall().init.method).toBe("POST");

    await cvApi.removeCollaborator("r1", "u1");
    expect(lastCall().url).toContain("/api/v1/cv/resumes/r1/collaborators/u1");
    expect(lastCall().init.method).toBe("DELETE");
  });

  it("handles LinkedIn OAuth", async () => {
    await cvApi.linkedinAuthorize();
    expect(lastCall().url).toContain("/api/v1/cv/import/linkedin/authorize");
    expect(lastCall().init.method).toBe("GET");

    await cvApi.linkedinCallback("code", "https://redirect");
    expect(lastCall().url).toContain("/api/v1/cv/import/linkedin/callback");
    expect(lastCall().init.method).toBe("POST");
    expect(lastCall().init.body).toBe(
      JSON.stringify({ code: "code", redirect_uri: "https://redirect" }),
    );
  });
});
