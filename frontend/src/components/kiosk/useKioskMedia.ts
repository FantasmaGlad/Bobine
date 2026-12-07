"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { unloadMedia } from "@/lib/player/mediaElement";
import { outputById, type OutputId } from "@/lib/outputs/outputs";
import type { OsdContent } from "@/lib/player/kioskFeedback";

const OSD_MS = 3000;
const REPORT_INTERVAL_MS = 1000;

export function useKioskOsd() {
  const [osd, setOsd] = useState<OsdContent>(null);
  const osdTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => {
    if (osdTimerRef.current) clearTimeout(osdTimerRef.current);
  }, []);
  const showOsd = useCallback((content: OsdContent) => {
    setOsd(content);
    if (osdTimerRef.current) clearTimeout(osdTimerRef.current);
    osdTimerRef.current = setTimeout(() => setOsd(null), OSD_MS);
  }, []);
  return [osd, showOsd] as const;
}

export function useKioskMedia(channel: OutputId) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const bgVideoRef = useRef<HTMLVideoElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [needsAudioUnlock, setNeedsAudioUnlock] = useState(false);

  useEffect(() => {
    const video = videoRef;
    const bgVideo = bgVideoRef;
    const audio = audioRef;
    return () => {
      unloadMedia(video.current);
      unloadMedia(bgVideo.current);
      unloadMedia(audio.current);
    };
  }, []);

  const tryPlay = useCallback((el: HTMLMediaElement | null | undefined) => {
    if (!el) return;
    el.play().catch(() => {
      if (!outputById(channel).wired) {
        el.muted = true;
        el.play().catch(() => {});
        setNeedsAudioUnlock(true);
      }
    });
  }, [channel]);

  const unlockAudio = useCallback(() => {
    for (const el of [videoRef.current, audioRef.current]) {
      if (el && el.src) {
        el.muted = false;
        el.play().catch(() => {});
      }
    }
    setNeedsAudioUnlock(false);
  }, []);

  return { videoRef, bgVideoRef, audioRef, needsAudioUnlock, tryPlay, unlockAudio };
}

export function usePositionReport(
  mediaRef: { current: HTMLMediaElement | null },
  isPrimary: boolean,
  report: (positionSeconds: number) => void,
) {
  const lastReportRef = useRef(0);
  return () => {
    const media = mediaRef.current;
    if (!media || !isPrimary) return;
    const now = Date.now();
    if (now - lastReportRef.current > REPORT_INTERVAL_MS) {
      lastReportRef.current = now;
      report(media.currentTime);
    }
  };
}
