"use client";

import { useEffect, useState } from "react";
import { anchorPosition, type ClockAnchor } from "@/lib/playback/playbackClock";

export interface TrackClock {
  anchor: ClockAnchor | null | undefined;
  fallback: number;
  serverNow: () => number;
  duration: number | null | undefined;
}

export function progressPercent(position: number, duration: number | null | undefined): number {
  return duration && duration > 0 ? Math.min(100, (position / duration) * 100) : 0;
}

export function useTrackPosition({ anchor, fallback, serverNow, duration }: TrackClock): number {
  const [anchoredPos, setLocalPos] = useState<number>(0);
  useEffect(() => {
    if (!anchor) return;
    const compute = () => {
      const position = anchorPosition(anchor, serverNow());
      setLocalPos(duration ? Math.min(position, duration) : position);
    };
    compute();
    if (!anchor.running) return;
    const timer = setInterval(compute, 100);
    return () => clearInterval(timer);
  }, [anchor, duration, serverNow]);
  return anchor ? anchoredPos : fallback;
}
