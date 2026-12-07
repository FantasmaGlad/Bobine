"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { CinemaVideo } from "@/lib/media/cinemaCatalog";
import type { DisplayOutput } from "@/lib/outputs/displayChannel";
import type { SendPlayback } from "@/lib/playback/sendCommand";

const LAUNCH_DEBOUNCE_MS = 1500;
const WARNING_MS = 6000;


export function useGridLaunch(sendCommand: SendPlayback, displayOutputCable: DisplayOutput | null, noScreenLabel: string) {
  const [launchWarning, setLaunchWarning] = useState<string | null>(null);
  const launchWarningTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastLaunchRef = useRef<number>(0);

  useEffect(() => {
    return () => {
      if (launchWarningTimerRef.current) clearTimeout(launchWarningTimerRef.current);
    };
  }, []);

  const handleSelect = useCallback((video: CinemaVideo) => {
    const now = Date.now();
    if (now - lastLaunchRef.current < LAUNCH_DEBOUNCE_MS) {
      return;
    }
    lastLaunchRef.current = now;
    sendCommand("cinema_command", {
      action: "launch",
      video_id: video.id,
      title: video.title,
      duration_seconds: video.duration_seconds,
    });
    if (displayOutputCable !== null && displayOutputCable !== "cinema") {
      setLaunchWarning(noScreenLabel);
      if (launchWarningTimerRef.current) clearTimeout(launchWarningTimerRef.current);
      launchWarningTimerRef.current = setTimeout(() => setLaunchWarning(null), WARNING_MS);
    }
  }, [sendCommand, displayOutputCable, noScreenLabel]);

  return { launchWarning, handleSelect };
}

export function useWallClock() {
  const [now, setNow] = useState<Date>(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return now;
}
