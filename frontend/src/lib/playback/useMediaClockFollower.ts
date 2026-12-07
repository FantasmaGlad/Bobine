"use client";

import { useEffect, useRef } from "react";
import { createClockFollower, type ClockTarget, type FollowerDeps } from "./mediaClockFollower.ts";

const FOLLOW_INTERVAL_MS = 200;

interface Options<S> {
  mediaRef: { current: HTMLMediaElement | null };
  state: S;
  select: (state: S) => ClockTarget;
  enabled?: boolean;
  rateCorrection?: boolean;
  isMediaForKey?: (el: HTMLMediaElement, key: string | number | null | undefined) => boolean;
  serverNow: () => number;
  tryPlay: (el: HTMLMediaElement | null | undefined) => void;
  onSeek?: () => void;
}

export function useMediaClockFollower<S>(options: Options<S>) {
  const { mediaRef, state, select, enabled = true } = options;
  const optionsRef = useRef(options);
  useEffect(() => {
    optionsRef.current = options;
  });

  const tickRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    const live = () => optionsRef.current;
    const deps: FollowerDeps = {
      media: () => mediaRef.current,
      target: () => live().select(live().state),
      enabled: () => live().enabled ?? true,
      rateCorrection: () => live().rateCorrection ?? true,
      isMediaForKey: () => live().isMediaForKey,
      serverNow: () => live().serverNow(),
      tryPlay: (el) => live().tryPlay(el),
      onSeek: () => live().onSeek?.(),
    };
    const follower = createClockFollower(deps);
    tickRef.current = follower.tick;
    const id = setInterval(follower.tick, FOLLOW_INTERVAL_MS);
    const onVisible = () => {
      if (document.visibilityState === "visible") follower.tick();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      tickRef.current = null;
      clearInterval(id);
      document.removeEventListener("visibilitychange", onVisible);
      follower.dispose();
    };
  }, [mediaRef]);

  const current = select(state);
  const anchor = current.anchor;
  useEffect(() => {
    tickRef.current?.();
  }, [anchor?.at_ms, anchor?.running, anchor?.pos, anchor?.rate, anchor?.epoch, current.mode, current.key, enabled]);
}
