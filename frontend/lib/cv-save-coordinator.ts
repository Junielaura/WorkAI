type SaveJob<T> = {
  resumeId: string;
  value: T;
  serialized: string;
};

type SaveEntry<T> = {
  job: SaveJob<T>;
  promise: Promise<void>;
  resolve: () => void;
  reject: (reason: unknown) => void;
};

export function createSaveCoordinator<T>(
  onSave: (job: SaveJob<T>) => Promise<void> | void,
  options?: { debounceMs?: number }
) {
  const debounceMs = options?.debounceMs ?? 800;
  let pendingTimeout: ReturnType<typeof setTimeout> | null = null;
  let pendingJob: SaveJob<T> | null = null;
  let lastSerialized: string | null = null;
  let active: SaveEntry<T> | null = null;
  const queue: SaveEntry<T>[] = [];

  const cancelPending = () => {
    if (pendingTimeout !== null) {
      clearTimeout(pendingTimeout);
      pendingTimeout = null;
    }
    pendingJob = null;
  };

  const pump = () => {
    if (active !== null) return;
    const next = queue.shift();
    if (next === undefined) return;
    run(next);
  };

  const run = (entry: SaveEntry<T>) => {
    active = entry;
    lastSerialized = entry.job.serialized;
    void (async () => {
      try {
        await onSave(entry.job);
        lastSerialized = entry.job.serialized;
        entry.resolve();
      } catch (error) {
        lastSerialized = null;
        entry.reject(error);
      } finally {
        if (active === entry) active = null;
        pump();
      }
    })();
  };

  const enqueue = (job: SaveJob<T>): Promise<void> => {
    if (active !== null && active.job.serialized === job.serialized) {
      return active.promise;
    }
    const queued = queue.find((entry) => entry.job.serialized === job.serialized);
    if (queued !== undefined) return queued.promise;

    let resolve!: () => void;
    let reject!: (reason: unknown) => void;
    const promise = new Promise<void>((res, rej) => {
      resolve = res;
      reject = rej;
    });
    const entry: SaveEntry<T> = { job, promise, resolve, reject };
    if (active === null) {
      run(entry);
    } else {
      queue.push(entry);
    }
    return promise;
  };

  const schedule = (job: SaveJob<T>, delay = debounceMs) => {
    if (lastSerialized !== null && lastSerialized === job.serialized) {
      return;
    }
    cancelPending();
    lastSerialized = job.serialized;
    pendingJob = job;
    pendingTimeout = setTimeout(() => {
      pendingTimeout = null;
      const next = pendingJob;
      pendingJob = null;
      if (next === null) return;
      void enqueue(next).catch(() => undefined);
    }, delay);
  };

  const flush = async (job: SaveJob<T>): Promise<void> => {
    cancelPending();
    await enqueue(job);
  };

  const getLastSerialized = (): string | null => lastSerialized;

  return {
    schedule,
    flush,
    getLastSerialized,
    debounceMs,
  };
}

export type { SaveJob };
