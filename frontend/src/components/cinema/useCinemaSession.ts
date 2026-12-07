"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { UP_NEXT_AUTOPLAY_SECONDS } from "@/components/cinema/UpNextLayer";
import type { CinemaVideo } from "@/lib/media/cinemaCatalog";
import { unloadMedia } from "@/lib/player/mediaElement";
import type { ClockAnchor } from "@/lib/playback/playbackClock";
import type { useCinemaDecks } from "./useCinemaDecks";

export type Phase = "grid" | "playing" | "ended";

export interface CinemaSync {
  anchor: ClockAnchor;
  videoId: number;
}

function useFreshSelection(videos: CinemaVideo[]) {
  const [selected, setSelected] = useState<CinemaVideo | null>(null);
  const fresh = selected && !(selected.thumbnail_path && selected.description)
    ? videos.find((v) => Number(v.id) === Number(selected.id))
    : undefined;
  if (selected && fresh && Object.entries(fresh).some(([key, value]) => selected[key as keyof typeof selected] !== value)) {
    setSelected({ ...selected, ...fresh });
  }
  return [selected, setSelected] as const;
}

function useUpNext() {
  const [upNext, setUpNext] = useState<CinemaVideo | null>(null);
  const [upNextRemaining, setUpNextRemaining] = useState(UP_NEXT_AUTOPLAY_SECONDS);
  const upNextTask = useRef<ReturnType<typeof setInterval> | null>(null);
  const clearUpNextTask = useCallback(() => {
    if (upNextTask.current) clearInterval(upNextTask.current);
    upNextTask.current = null;
  }, []);
  const runUpNextTask = useCallback((step: () => void) => {
    upNextTask.current = setInterval(step, 1000);
  }, []);
  useEffect(() => clearUpNextTask, [clearUpNextTask]);
  return { upNext, setUpNext, upNextRemaining, setUpNextRemaining, runUpNextTask, clearUpNextTask };
}

export function useCinemaSession(videos: CinemaVideo[], decks: ReturnType<typeof useCinemaDecks>) {
  const { deckA, deckB, videoRef, setIsPlaying, setNeedsTap, startPlayback } = decks;
  const [endedVideo, setEndedVideo] = useState<CinemaVideo | null>(null);
  const [phase, setPhase] = useState<Phase>("grid");
  const [selected, setSelected] = useFreshSelection(videos);
  const [position, setPosition] = useState(0);
  const [cinemaSync, setCinemaSync] = useState<CinemaSync | null>(null);
  const { upNext, setUpNext, upNextRemaining, setUpNextRemaining, runUpNextTask, clearUpNextTask } = useUpNext();

  const handleSelect = useCallback((video: CinemaVideo) => {
    setCinemaSync(null);
    clearUpNextTask();
    setUpNext(null);
    setEndedVideo(null);
    setSelected(video);
    setPhase("playing");
    setPosition(0);
    startPlayback(video);
  }, [startPlayback, clearUpNextTask, setUpNext, setSelected]);

  const backToMenu = useCallback(() => {
    setCinemaSync(null);
    clearUpNextTask();
    unloadMedia(deckA.current);
    unloadMedia(deckB.current);
    setPhase("grid");
    setSelected(null);
    setUpNext(null);
    setEndedVideo(null);
    setIsPlaying(false);
    setNeedsTap(false);
    setPosition(0);
  }, [clearUpNextTask, deckA, deckB, setIsPlaying, setNeedsTap, setUpNext, setSelected]);

  const handleEnded = useCallback(() => {
    setCinemaSync(null);
    videoRef.current?.pause();
    setIsPlaying(false);
    if (selected) setEndedVideo(selected);
    const candidates = videos.filter((v) => v.id !== selected?.id);
    if (candidates.length === 0) return backToMenu();
    const next = candidates[Math.floor(Math.random() * candidates.length)];
    setUpNext(next);
    setUpNextRemaining(UP_NEXT_AUTOPLAY_SECONDS);
    setPhase("ended");
    clearUpNextTask();
    runUpNextTask(() => {
      setUpNextRemaining((prev) => {
        if (prev > 1) return prev - 1;
        clearUpNextTask();
        handleSelect(next);
        return 0;
      });
    });
  }, [videos, selected, backToMenu, handleSelect, clearUpNextTask, runUpNextTask, setIsPlaying, setUpNext, setUpNextRemaining, videoRef]);

  return {
    phase, selected, endedVideo, setEndedVideo, position, setPosition, cinemaSync, setCinemaSync,
    upNext, upNextRemaining, handleSelect, backToMenu, handleEnded,
  };
}
