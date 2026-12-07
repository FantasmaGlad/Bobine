"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getApiUrl } from "@/lib/api/apiUrl";
import type { CinemaVideo } from "@/lib/media/cinemaCatalog";
import { videoStreamUrl } from "@/lib/player/clientCodecSupport";
import { unloadMedia } from "@/lib/player/mediaElement";

export type Deck = "A" | "B";

const DECK_UNLOAD_MS = 450;

function prepare(el: HTMLVideoElement, video: CinemaVideo) {
  el.src = videoStreamUrl(getApiUrl, video.id);
  el.currentTime = 0;
  el.volume = 1.0;
  el.muted = false;
  el.load();
}

export function useCinemaDecks(wakeControls: () => void) {
  const deckA = useRef<HTMLVideoElement | null>(null);
  const deckB = useRef<HTMLVideoElement | null>(null);
  const [activeDeck, setActiveDeck] = useState<Deck>("A");
  const activeDeckRef = useRef<Deck>("A");
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [needsTap, setNeedsTap] = useState(false);
  const deckUnloadTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    activeDeckRef.current = activeDeck;
    videoRef.current = activeDeck === "A" ? deckA.current : deckB.current;
  }, [activeDeck]);

  useEffect(() => {
    const a = deckA;
    const b = deckB;
    return () => {
      if (deckUnloadTimer.current) clearTimeout(deckUnloadTimer.current);
      unloadMedia(a.current);
      unloadMedia(b.current);
    };
  }, []);

  const failPlay = () => {
    setIsPlaying(false);
    setNeedsTap(true);
  };

  const swapDecks = useCallback((idle: HTMLVideoElement, current: HTMLVideoElement, video: CinemaVideo) => {
    if (deckUnloadTimer.current) clearTimeout(deckUnloadTimer.current);
    deckUnloadTimer.current = null;
    prepare(idle, video);
    idle.addEventListener("canplay", () => {
      idle.play().then(() => {
        setIsPlaying(true);
        const next = activeDeckRef.current === "A" ? "B" : "A";
        activeDeckRef.current = next;
        setActiveDeck(next);
        videoRef.current = idle;
        deckUnloadTimer.current = setTimeout(() => {
          deckUnloadTimer.current = null;
          unloadMedia(current);
        }, DECK_UNLOAD_MS);
      }).catch(failPlay);
    }, { once: true });
  }, []);

  const startPlayback = useCallback((video: CinemaVideo) => {
    const current = activeDeckRef.current === "A" ? deckA.current : deckB.current;
    const idle = activeDeckRef.current === "A" ? deckB.current : deckA.current;
    setNeedsTap(false);
    wakeControls();
    if (isPlaying && idle && current) return swapDecks(idle, current, video);
    const target = current || idle;
    if (!target) return;
    prepare(target, video);
    target.play().then(() => setIsPlaying(true)).catch(failPlay);
  }, [isPlaying, wakeControls, swapDecks]);

  return { deckA, deckB, activeDeck, videoRef, isPlaying, setIsPlaying, needsTap, setNeedsTap, startPlayback };
}

export function useControlsVisibility(hideAfterMs: number) {
  const [controlsVisible, setControlsVisible] = useState(true);
  const controlsTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => {
    if (controlsTimer.current) clearTimeout(controlsTimer.current);
  }, []);
  const wakeControls = useCallback(() => {
    setControlsVisible(true);
    if (controlsTimer.current) clearTimeout(controlsTimer.current);
    controlsTimer.current = setTimeout(() => setControlsVisible(false), hideAfterMs);
  }, [hideAfterMs]);
  return { controlsVisible, wakeControls };
}
