"use client";

import { useCallback, useEffect, useRef } from "react";
import { usePlaybackSocket, PlaybackEvent } from "@/lib/playback/usePlaybackSocket";
import { useAudioClockFollower } from "@/lib/playback/useAudioClockFollower";
import { useVideoClockFollower } from "@/lib/playback/useVideoClockFollower";
import { useDisplayOutputRedirect } from "@/lib/outputs/useDisplayOutputRedirect";
import { useApplySubtitleMode, useVideoSubtitles } from "@/lib/media/subtitles";
import { useVideoChapters } from "@/lib/media/chapters";
import { useStoryboard } from "@/lib/player/useStoryboard";
import { useMediaSound } from "@/lib/player/useMediaSound";
import { getApiUrl } from "@/lib/api/apiUrl";
import type { OsdContent, SeekHud } from "@/lib/player/kioskFeedback";
import type { VolumeState } from "@/lib/player/volumeHud";
import type { OutputId } from "@/lib/outputs/outputs";
import { applyKioskEvent } from "./kioskEvents";
import { useStallWatchdog } from "./useStallWatchdog";
import { useKioskControls } from "./useKioskControls";
import { usePositionReport, type useKioskMedia } from "./useKioskMedia";

interface KioskPlayback {
  channel: OutputId;
  media: ReturnType<typeof useKioskMedia>;
  showOsd: (content: OsdContent) => void;
  showVolumeHud: (state: VolumeState) => void;
  showSeekHud: (hud: SeekHud) => void;
}

export function useKioskPlayback({ channel, media, showOsd, showVolumeHud, showSeekHud }: KioskPlayback) {
  const { videoRef, bgVideoRef, audioRef, tryPlay } = media;
  const lastSeekTimeRef = useRef(0);
  const isPrimaryRef = useRef(false);
  const handleEvent = useCallback(
    (evt: PlaybackEvent) => applyKioskEvent(
      evt,
      { video: videoRef.current, bgVideo: bgVideoRef.current, audio: audioRef.current },
      { isPrimary: () => isPrimaryRef.current, lastSeekTime: () => lastSeekTimeRef.current, tryPlay, showOsd, showVolumeHud, showSeekHud },
    ),
    [videoRef, bgVideoRef, audioRef, showOsd, showVolumeHud, showSeekHud, tryPlay]
  );

  const { state, sendCommand, serverNow, isPrimary, isMirror, displayOutputs } = usePlaybackSocket(handleEvent, "kiosk", channel, undefined, "kiosk");

  const subtitles = useVideoSubtitles(state.current_video?.id, getApiUrl);
  useApplySubtitleMode([videoRef], subtitles, state.subtitle ?? null);
  const chapters = useVideoChapters(state.current_video?.id, getApiUrl);
  const storyboard = useStoryboard(state.current_video?.id);
  useVideoClockFollower({
    videoRef,
    state,
    rateCorrection: isMirror,
    serverNow,
    tryPlay,
    onSeek: () => {
      lastSeekTimeRef.current = Date.now();
    },
  });
  useAudioClockFollower({ audioRef, state, rateCorrection: isMirror, serverNow, tryPlay });
  useEffect(() => {
    isPrimaryRef.current = isPrimary;
  }, [isPrimary]);
  useDisplayOutputRedirect("kiosk", displayOutputs);

  const handleTimeUpdate = usePositionReport(videoRef, isPrimary, (position) => sendCommand("report_position", { position_seconds: position }));
  const handleAudioTimeUpdate = usePositionReport(audioRef, isPrimary, (position) => sendCommand("audio_report_position", { position_seconds: position }));

  useStallWatchdog(videoRef, lastSeekTimeRef);
  useMediaSound(videoRef, state.sound);
  useMediaSound(audioRef, state.sound);
  useKioskControls({ state, chapters, videoRef, audioRef, sendCommand, showSeekHud, showVolumeHud });


  return { state, sendCommand, subtitles, chapters, storyboard, handleTimeUpdate, handleAudioTimeUpdate };
}
