"use client";

import type { RefObject } from "react";
import { useKioskRemote } from "@/lib/input/useKioskRemote";
import { chapterJumpTarget, type Chapter } from "@/lib/media/chapters";
import { useScrubber } from "@/lib/player/useScrubber";
import { adjustMediaVolume, VOLUME_STEP, type VolumeState } from "@/lib/player/volumeHud";
import type { SeekHud } from "@/lib/player/kioskFeedback";
import type { PlaybackState } from "@/lib/playback/usePlaybackSocket";
import type { SendPlayback } from "@/lib/playback/sendCommand";

interface KioskControls {
  state: PlaybackState;
  chapters: Chapter[];
  videoRef: RefObject<HTMLVideoElement | null>;
  audioRef: RefObject<HTMLAudioElement | null>;
  sendCommand: SendPlayback;
  showSeekHud: (hud: SeekHud) => void;
  showVolumeHud: (state: VolumeState) => void;
}

export function togglePlayback(state: PlaybackState, sendCommand: KioskControls["sendCommand"]): void {
  if (state.current_video) {
    sendCommand(state.state === "playing" ? "pause" : "play");
  } else if (state.current_audio_course) {
    sendCommand(state.audio_playing ? "pause" : "play");
  }
}

export function useKioskControls({ state, chapters, videoRef, audioRef, sendCommand, showSeekHud, showVolumeHud }: KioskControls) {
  const scrubber = useScrubber();

  const seekVideoTo = (seconds: number) => {
    sendCommand("seek", { position_seconds: seconds });
    showSeekHud({ position: seconds, duration: videoRef.current?.duration || state.current_video?.duration_seconds || 0 });
  };

  const mediaDuration = () => videoRef.current?.duration || state.current_video?.duration_seconds || audioRef.current?.duration || 0;
  const scrubTarget = {
    onPreview: (seconds: number) => showSeekHud({ position: seconds, duration: mediaDuration() }),
    onCommit: (seconds: number) => {
      if (state.current_video) seekVideoTo(seconds);
      else if (state.current_audio_course) sendCommand("seek", { position_seconds: seconds });
    },
    onChapter: (direction: 1 | -1, from: number) => {
      const target = state.current_video ? chapterJumpTarget(chapters, from, direction === 1 ? "next" : "prev") : null;
      if (target === null) return false;
      seekVideoTo(target);
      return true;
    },
  };
  const scrub = (direction: 1 | -1) => {
    if (state.current_video) scrubber.press(direction, videoRef.current?.currentTime || state.position_seconds || 0, mediaDuration(), scrubTarget);
    else if (state.current_audio_course) scrubber.press(direction, audioRef.current?.currentTime || state.audio_position_seconds || 0, mediaDuration(), scrubTarget);
  };

  const jumpChapter = (direction: "next" | "prev") => {
    if (!state.current_video) return;
    const cur = videoRef.current?.currentTime || state.position_seconds || 0;
    const target = chapterJumpTarget(chapters, cur, direction);
    if (target !== null) seekVideoTo(target);
  };

  const volume = (delta: number, mute = false) =>
    showVolumeHud(adjustMediaVolume([videoRef.current, audioRef.current], delta, mute));

  useKioskRemote(() => ({
    onPlayPause: () => togglePlayback(state, sendCommand),
    onEnter: () => togglePlayback(state, sendCommand),
    onLeft: () => scrub(-1),
    onRight: () => scrub(1),
    onChapterNext: () => jumpChapter("next"),
    onChapterPrev: () => jumpChapter("prev"),
    onVolumeUp: () => volume(VOLUME_STEP),
    onVolumeDown: () => volume(-VOLUME_STEP),
    onBack: () => {
      if (state.current_video || state.current_audio_course) sendCommand("stop");
    },
    onMute: () => volume(0, true),
  }));
}
