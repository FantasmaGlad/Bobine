"use client";

import type { PlaybackState } from "@/lib/playback/usePlaybackSocket";
import { useMediaClockFollower } from "@/lib/playback/useMediaClockFollower";
import type { ClockTarget } from "@/lib/playback/mediaClockFollower";

interface AudioOptions {
  audioRef: React.RefObject<HTMLAudioElement | null>;
  state: PlaybackState;
  rateCorrection?: boolean;
  serverNow: () => number;
  tryPlay: (el: HTMLMediaElement | null | undefined) => void;
  onSeek?: () => void;
}

export function selectAudioTarget(state: PlaybackState): ClockTarget {
  if (!state.current_audio_course || state.state !== "coach_mode" || state.audio_track_index === null) {
    return { anchor: null, mode: null };
  }
  const track = state.audio_tracks?.[state.audio_track_index];
  return {
    anchor: state.audio_clock,
    mode: state.audio_playing ? "playing" : "paused",
    key: track ? track.id : null,
  };
}

export function useAudioClockFollower({ audioRef, state, rateCorrection, serverNow, tryPlay, onSeek }: AudioOptions) {
  useMediaClockFollower({ mediaRef: audioRef, state, select: selectAudioTarget, rateCorrection, serverNow, tryPlay, onSeek });
}
