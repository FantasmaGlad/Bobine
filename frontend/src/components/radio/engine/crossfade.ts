import type { RadioRepeatMode } from "@/lib/radio/useRadioSocket";

export interface CrossfadeState<T> {
  next_track: T | null;
  index: number | null;
  repeat: RadioRepeatMode;
  crossfade_seconds: number;
}

export interface CrossfadeFlags {
  crossfading: boolean;
  graphReady: boolean;
  announcing: boolean;
}

export function crossfadeSeconds(state: { crossfade_seconds: number }) {
  return Math.max(0, state.crossfade_seconds || 0);
}

export function crossfadeDurationMs(seconds: number) {
  return Math.max(200, seconds * 1000);
}

export function crossfadeTarget<T>(
  state: CrossfadeState<T>,
  el: { duration: number; currentTime: number },
  flags: CrossfadeFlags,
): T | null {
  if (flags.crossfading || !flags.graphReady || flags.announcing) return null;
  if (state.repeat === "track") return null;
  const { duration, currentTime } = el;
  if (!isFinite(duration) || duration <= 0) return null;
  const seconds = crossfadeSeconds(state);
  if (seconds <= 0 || duration - currentTime > seconds) return null;
  return state.index === null ? null : state.next_track;
}
