"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { displayedPosition, seekSettled, type RemoteCinema, type Seek } from "./nowPlayingClock";
import type { SendPlayback } from "@/lib/playback/sendCommand";

const TICK_MS = 250;
const STALE_MS = 8000;
const SEEK_HOLD_MS = 2000;

type Live<T> = T & { playing: boolean; position_seconds: number };


interface CommandRefs<V> {
  viewRef: { current: V | null };
  seekRef: { current: Seek | null };
  pendingRef: { current: boolean | null };
  sendCommand: SendPlayback;
  tick: () => void;
}

function useNowPlayingCommands<V extends { playing: boolean; position_seconds: number; duration_seconds?: number }>({
  viewRef, seekRef, pendingRef, sendCommand, tick,
}: CommandRefs<V>) {
  const seekTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => {
    if (seekTimerRef.current) clearTimeout(seekTimerRef.current);
  }, [tick]);

  const holdSeek = useCallback((position: number) => {
    seekRef.current = { position, timestamp: Date.now() };
    if (seekTimerRef.current) clearTimeout(seekTimerRef.current);
    seekTimerRef.current = setTimeout(() => {
      seekRef.current = null;
    }, SEEK_HOLD_MS);
    sendCommand("cinema_command", { action: "seek", position_seconds: position });
    tick();
  }, [sendCommand, tick, seekRef]);

  const playPause = useCallback(() => {
    const view = viewRef.current;
    if (!view) return;
    pendingRef.current = !view.playing;
    sendCommand("cinema_command", { action: pendingRef.current ? "play" : "pause" });
    tick();
  }, [sendCommand, tick, viewRef, pendingRef]);

  const seekDelta = useCallback((delta: number) => {
    const view = viewRef.current;
    if (!view) return;
    const base = seekRef.current ? seekRef.current.position : view.position_seconds;
    holdSeek(Math.max(0, Math.min(base + delta, view.duration_seconds || Infinity)));
  }, [holdSeek, viewRef, seekRef]);

  const stop = useCallback(() => {
    sendCommand("cinema_command", { action: "stop" });
    pendingRef.current = null;
    seekRef.current = null;
  }, [sendCommand, pendingRef, seekRef]);

  return { holdSeek, playPause, seekDelta, stop };
}

export function useNowPlaying<T extends RemoteCinema>(cinemaState: T | null | undefined, sendCommand: SendPlayback, smooth = false) {
  const [nowPlaying, setNowPlaying] = useState<Live<T> | null>(null);
  const stateRef = useRef(cinemaState);
  const receivedAtRef = useRef(0);
  const pendingRef = useRef<boolean | null>(null);
  const seekRef = useRef<Seek | null>(null);
  const smoothedRef = useRef(0);
  const lastTickRef = useRef(0);
  const viewRef = useRef<Live<T> | null>(null);

  const tick = useCallback(() => {
    const now = Date.now();
    const report = stateRef.current;
    const raw = report && report.title && now - receivedAtRef.current < STALE_MS ? report : null;
    const playing = pendingRef.current ?? raw?.playing ?? false;
    const dt = Math.max(0, Math.min(1, (now - lastTickRef.current) / 1000));
    lastTickRef.current = now;
    const position = displayedPosition({
      raw,
      playing,
      seek: seekRef.current,
      now,
      receivedAt: receivedAtRef.current,
      previous: smoothedRef.current,
      dt,
      smooth,
    });
    smoothedRef.current = position;
    viewRef.current = raw ? { ...raw, playing, position_seconds: position } : null;
    setNowPlaying(viewRef.current);
  }, [smooth]);

  useEffect(() => {
    const now = Date.now();
    stateRef.current = cinemaState;
    receivedAtRef.current = now;
    pendingRef.current = null;
    if (seekRef.current && seekSettled(seekRef.current, cinemaState, now)) seekRef.current = null;
    const id = setTimeout(tick, 0);
    return () => clearTimeout(id);
  }, [cinemaState, tick]);

  useEffect(() => {
    const id = setInterval(tick, TICK_MS);
    return () => clearInterval(id);
  }, [tick]);

  const { playPause, seekDelta, holdSeek, stop } = useNowPlayingCommands({ viewRef, seekRef, pendingRef, sendCommand, tick });

  return { nowPlaying, playPause, seekDelta, commitSeek: holdSeek, stop };
}

export type NowPlaying<T extends RemoteCinema = RemoteCinema> = ReturnType<typeof useNowPlaying<T>>;
