export interface Seek {
  position: number;
  timestamp: number;
}

export interface RemoteCinema {
  title?: string | null;
  playing?: boolean;
  position_seconds?: number;
  duration_seconds?: number;
}

export interface ClockInput {
  raw: RemoteCinema | null;
  playing: boolean;
  seek: Seek | null;
  now: number;
  receivedAt: number;
  previous: number;
  dt: number;
  smooth: boolean;
}

const RESYNC_GAP_S = 2.5;
const LAG_ALLOWANCE_S = 0.5;
const SEEK_SETTLE_S = 1.2;

const sinceSeconds = (now: number, from: number) => Math.max(0, (now - from) / 1000);

export function displayedPosition({ raw, playing, seek, now, receivedAt, previous, dt, smooth }: ClockInput): number {
  if (!raw) return 0;
  const duration = raw.duration_seconds || Infinity;
  if (seek) return Math.min(duration, seek.position + (playing ? sinceSeconds(now, seek.timestamp) : 0));
  const base = raw.position_seconds ?? 0;
  const reported = Math.min(duration, base + (raw.playing ? sinceSeconds(now, receivedAt) : 0));
  if (!smooth) return reported;
  if (!playing) return base;
  const expected = previous + dt;
  return Math.min(duration, Math.abs(expected - reported) >= RESYNC_GAP_S ? reported : Math.max(expected, reported - LAG_ALLOWANCE_S));
}

export function seekSettled(seek: Seek, state: RemoteCinema | null | undefined, now: number): boolean {
  const elapsed = (now - seek.timestamp) / 1000;
  const expected = seek.position + (state?.playing ? elapsed : 0);
  return Math.abs((state?.position_seconds ?? 0) - expected) < RESYNC_GAP_S || elapsed > SEEK_SETTLE_S;
}
