import { afterEach, describe, expect, it, vi } from "vitest";

import { createSaveCoordinator, type SaveJob } from "../lib/cv-save-coordinator";
import type { ResumeDraft } from "../lib/cv-api";

type Value = { revision: number };

function job(serialized: string): SaveJob<Value> {
  return {
    resumeId: "resume-1",
    value: { revision: Number(serialized) },
    serialized,
  };
}

afterEach(() => {
  vi.useRealTimers();
});

describe("createSaveCoordinator", () => {
  it("cancels a debounced save and flushes the latest job immediately", async () => {
    vi.useFakeTimers();
    const saved: string[] = [];
    const coordinator = createSaveCoordinator<Value>(async (next) => {
      saved.push(next.serialized);
    });

    coordinator.schedule(job("1"), 800);
    await coordinator.flush(job("2"));
    expect(saved).toEqual(["2"]);

    await vi.advanceTimersByTimeAsync(800);
    expect(saved).toEqual(["2"]);
  });

  it("waits for an in-flight save before running the flushed job", async () => {
    const events: string[] = [];
    let markStarted!: () => void;
    const started = new Promise<void>((resolve) => {
      markStarted = resolve;
    });
    let releaseFirst!: () => void;
    const firstGate = new Promise<void>((resolve) => {
      releaseFirst = resolve;
    });

    const coordinator = createSaveCoordinator<Value>(async (next) => {
      events.push(`start:${next.serialized}`);
      if (next.serialized === "1") {
        markStarted();
        await firstGate;
      }
      events.push(`end:${next.serialized}`);
    });

    const first = coordinator.flush(job("1"));
    const second = coordinator.flush(job("2"));
    await started;
    expect(events).toEqual(["start:1"]);

    releaseFirst();
    await Promise.all([first, second]);
    expect(events).toEqual(["start:1", "end:1", "start:2", "end:2"]);
  });

  it("deduplicates identical in-flight saves", async () => {
    let calls = 0;
    const coordinator = createSaveCoordinator<Value>(async () => {
      calls += 1;
    });

    await Promise.all([coordinator.flush(job("1")), coordinator.flush(job("1"))]);
    expect(calls).toBe(1);
  });

  it("keeps a failed save from blocking the next queued save", async () => {
    const events: string[] = [];
    const coordinator = createSaveCoordinator<Value>(async (next) => {
      events.push(next.serialized);
      if (next.serialized === "1") throw new Error("save failed");
    });

    await expect(coordinator.flush(job("1"))).rejects.toThrow("save failed");
    await coordinator.flush(job("2"));
    expect(events).toEqual(["1", "2"]);
  });

  it("flushPendingSave cancels pending autosave before API operations", async () => {
    vi.useFakeTimers();
    const saved: string[] = [];
    const coordinator = createSaveCoordinator<ResumeDraft>(
      async (job) => {
        saved.push(job.serialized);
      },
    );

    // Schedule an autosave (simulating the 800ms debounce)
    coordinator.schedule(
      { resumeId: "resume-1" as string, value: { title: "Test" } as ResumeDraft, serialized: "1" },
      800,
    );

    // Before the 800ms timeout fires, trigger flushPendingSave
    // This should cancel the pending save and prevent it from running
    void coordinator.flush({
      resumeId: "resume-1" as string,
      value: { title: "Flushed" } as ResumeDraft,
      serialized: "2",
    } as SaveJob<ResumeDraft>);

    // Advance past the debounce period - the flushed job should have run,
    // the original scheduled job should be cancelled
    await vi.advanceTimersByTimeAsync(800);
    // Only the flushed job's serialized content should have been saved
    expect(saved).toEqual(["2"]);
  });
});
