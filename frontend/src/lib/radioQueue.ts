export const QUEUE_PAGE = 100;
export const QUEUE_PAGE_MAX = 1000;

export interface LoadedQueue<T> {
  revision: number;
  first: number;
  tracks: T[];
}

export function keptTracks<T>(loaded: LoadedQueue<T>, revision: number, first: number): T[] {
  const skipped = first - loaded.first;
  if (loaded.revision !== revision || skipped < 0 || skipped > loaded.tracks.length) return [];
  return skipped === 0 ? loaded.tracks : loaded.tracks.slice(skipped);
}

export function missingPage(kept: number, wanted: number, upcoming: number): number {
  return Math.min(QUEUE_PAGE_MAX, Math.max(0, Math.min(wanted, upcoming) - kept));
}
