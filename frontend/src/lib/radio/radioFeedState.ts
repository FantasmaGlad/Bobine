import type { RadioRoute } from "../outputs/audioRoute.ts";
import { RADIO_CHANNELS, type RadioChannelId } from "../outputs/outputs.ts";
import { clampMix, smoothLevel, type MeterId, type RadioMix } from "./radioMix.ts";
import { clampSound, type RadioSoundSettings } from "./radioSound.ts";

export interface RadioFeedChannel {
  playing: boolean;
  title: string | null;
  mix: RadioMix;
  sound: RadioSoundSettings;
  route: RadioRoute | null;
}

export type FeedLevels = Partial<Record<MeterId, number>>;

export interface RadioFeed {
  connected: boolean;
  channels: Partial<Record<RadioChannelId, RadioFeedChannel>>;
  levels: Partial<Record<RadioChannelId, FeedLevels>>;
}

export type LevelStamps = Partial<Record<RadioChannelId, number>>;

export const LEVEL_STALE_MS = 600;

interface ChannelReport {
  playing?: unknown;
  current_track?: { title?: string | null } | null;
  mix?: Parameters<typeof clampMix>[0];
  sound?: Parameters<typeof clampSound>[0];
  route?: RadioRoute | null;
}

export function feedChannel(data: ChannelReport | null | undefined): RadioFeedChannel {
  const report = data ?? {};
  return {
    playing: !!report.playing,
    title: report.current_track?.title ?? null,
    mix: clampMix(report.mix),
    sound: clampSound(report.sound),
    route: report.route ?? null,
  };
}

export function decayLevels(current: RadioFeed["levels"], stamps: LevelStamps, now: number): RadioFeed["levels"] {
  let changed = false;
  const next: RadioFeed["levels"] = {};
  for (const channel of RADIO_CHANNELS) {
    const meters = current[channel];
    if (!meters) continue;
    const stale = now - (stamps[channel] ?? 0) > LEVEL_STALE_MS;
    const entry: FeedLevels = {};
    for (const [id, value] of Object.entries(meters) as Array<[MeterId, number]>) {
      const lowered = stale ? smoothLevel(value, 0) : value;
      if (lowered !== value) changed = true;
      entry[id] = lowered;
    }
    next[channel] = entry;
  }
  return changed ? next : current;
}
