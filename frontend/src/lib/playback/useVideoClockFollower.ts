"use client";

import type { PlaybackState } from "@/lib/playback/usePlaybackSocket";
import { useMediaClockFollower } from "@/lib/playback/useMediaClockFollower";
import type { ClockTarget } from "@/lib/playback/mediaClockFollower";

interface VideoOptions {
  videoRef: React.RefObject<HTMLVideoElement | null>;
  state: PlaybackState;
  rateCorrection?: boolean;
  serverNow: () => number;
  tryPlay: (el: HTMLMediaElement | null | undefined) => void;
  onSeek?: () => void;
}

export function selectVideoTarget(state: PlaybackState): ClockTarget {
  if (!state.current_video || (state.state !== "playing" && state.state !== "paused")) {
    return { anchor: null, mode: null };
  }
  return { anchor: state.clock, mode: state.state, key: state.current_video.id };
}

export function useVideoClockFollower({ videoRef, state, rateCorrection, serverNow, tryPlay, onSeek }: VideoOptions) {
  useMediaClockFollower({ mediaRef: videoRef, state, select: selectVideoTarget, rateCorrection, serverNow, tryPlay, onSeek });
}
