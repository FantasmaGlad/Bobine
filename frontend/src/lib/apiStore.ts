import { singleFlight, type Flight } from "./singleFlight.ts";

export type Failure = "http" | "network" | null;

export interface Snapshot<T> {
  data: T | undefined;
  failure: Failure;
}

export class HttpStatusError extends Error {
  readonly status: number;
  constructor(status: number) {
    super(`HTTP ${status}`);
    this.status = status;
  }
}

export type Load = (path: string) => Promise<unknown>;

const EMPTY: Snapshot<never> = { data: undefined, failure: null };
export const STORE_CAPACITY = 64;

export function createApiStore(load: Load, capacity = STORE_CAPACITY) {
  const entries = new Map<string, Snapshot<unknown>>();
  const listeners = new Map<string, Set<() => void>>();
  const flights = new Map<string, Flight>();

  const evict = () => {
    for (const path of entries.keys()) {
      if (entries.size <= capacity) return;
      if (listeners.get(path)?.size) continue;
      entries.delete(path);
      flights.delete(path);
    }
  };

  const write = (path: string, snapshot: Snapshot<unknown>) => {
    entries.delete(path);
    entries.set(path, snapshot);
    evict();
    for (const listener of [...(listeners.get(path) ?? [])]) listener();
  };

  const fetchOnce = (path: string) => load(path).then(
    (data) => write(path, { data, failure: null }),
    (error: unknown) => {
      console.warn(`Lecture de ${path} impossible`, error);
      write(path, { data: entries.get(path)?.data, failure: error instanceof HttpStatusError ? "http" : "network" });
    },
  );

  return {
    read<T>(path: string): Snapshot<T> {
      return (entries.get(path) as Snapshot<T> | undefined) ?? EMPTY;
    },
    revalidate(path: string): Promise<void> {
      let flight = flights.get(path);
      if (!flight) {
        flight = singleFlight();
        flights.set(path, flight);
      }
      return flight(() => fetchOnce(path));
    },
    update<T>(path: string, change: (current: T | undefined) => T): void {
      write(path, { data: change(entries.get(path)?.data as T | undefined), failure: null });
    },
    subscribe(path: string, listener: () => void): () => void {
      const set = listeners.get(path) ?? new Set();
      set.add(listener);
      listeners.set(path, set);
      return () => {
        set.delete(listener);
        if (set.size === 0) listeners.delete(path);
        evict();
      };
    },
  };
}

export type ApiStore = ReturnType<typeof createApiStore>;
