"use client";

import { useEffect, useMemo } from "react";
import { seekWhenReady } from "@/components/cinema/media";
import type { CinemaVideo } from "@/lib/media/cinemaCatalog";
import type { ClockTarget } from "@/lib/playback/mediaClockFollower";
import { useMediaClockFollower } from "@/lib/playback/useMediaClockFollower";
import type { CinemaCommandExtra } from "@/lib/playback/usePlaybackSocket";
import type { useCinemaDecks } from "./useCinemaDecks";
import type { CinemaSync, useCinemaSession } from "./useCinemaSession";

export type CinemaCommand = (action: string, positionSeconds: number, videoId?: number, extra?: CinemaCommandExtra) => void;

function selectCinemaTarget(sync: CinemaSync | null): ClockTarget {
  if (!sync) return { anchor: null, mode: null };
  return { anchor: sync.anchor, mode: sync.anchor.running ? "playing" : "paused", key: sync.videoId };
}

interface RemoteCommands {
  cinemaCmdRef: { current: CinemaCommand | null };
  lastSeekRef: { current: number };
  videos: CinemaVideo[];
  decks: ReturnType<typeof useCinemaDecks>;
  session: ReturnType<typeof useCinemaSession>;
  serverNow: () => number;
}

export function useCinemaRemoteCommands({ cinemaCmdRef, lastSeekRef, videos, decks, session, serverNow }: RemoteCommands) {
  const { videoRef, setIsPlaying } = decks;
  const { phase, backToMenu, handleSelect, selected, setCinemaSync, setPosition, cinemaSync } = session;
  useEffect(() => {
    cinemaCmdRef.current = (action, positionSeconds, videoId, extra) => {
      if (action === "stop") return backToMenu();
      if (action === "launch") {
        const known = videos.find((v) => Number(v.id) === Number(videoId));
        const video = known ?? (videoId ? { id: Number(videoId), title: extra?.title || "", program: null, release: null, duration_seconds: extra?.duration_seconds ?? null, thumbnail_path: null } : undefined);
        if (!video) return;
        handleSelect(video);
        if (extra?.clock && extra.clock_video_id === Number(video.id)) setCinemaSync({ anchor: extra.clock, videoId: extra.clock_video_id });
        return;
      }
      const el = videoRef.current;
      if (!el || phase !== "playing") return;
      if (action === "pause") {
        el.pause();
        setIsPlaying(false);
      } else if (action === "play") {
        el.play().then(() => setIsPlaying(true)).catch(() => {});
      } else if (action === "seek") {
        lastSeekRef.current = Date.now();
        seekWhenReady(el, positionSeconds, () => setPosition(positionSeconds));
      }
      if (extra?.clock && extra.clock_video_id !== undefined && Number(selected?.id) === extra.clock_video_id) {
        setCinemaSync({ anchor: extra.clock, videoId: extra.clock_video_id });
      }
    };
  }, [phase, backToMenu, videos, handleSelect, selected?.id, cinemaCmdRef, lastSeekRef, setCinemaSync, setIsPlaying, setPosition, videoRef]);

  const cinemaMediaRef = useMemo(() => ({ get current() { return videoRef.current; } }), [videoRef]);
  useMediaClockFollower({
    mediaRef: cinemaMediaRef,
    state: cinemaSync,
    select: selectCinemaTarget,
    rateCorrection: false,
    isMediaForKey: (el, key) => el.src.includes(`/videos/${key}/stream`),
    serverNow,
    tryPlay: (el) => { el?.play().catch(() => {}); },
    onSeek: () => { lastSeekRef.current = Date.now(); },
  });
}

