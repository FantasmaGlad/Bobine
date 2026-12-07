"use client";

import { useEffect, useState } from "react";

import { getApiUrl } from "@/lib/api/apiUrl";
import type { OutputId } from "@/lib/outputs/outputs";
import { useApiList, useApiResource } from "@/lib/api/useApiResource";

import { occurrencesPath, upcomingOnly } from "@/lib/schedule/upcoming";
import type { BackgroundSummary, InterruptedState, OccurrenceSummary, PlaylistSummary, VideoSummary } from "./types";

const INTERRUPTED_EVENTS = ["interrupted_change"];

function useUpcoming(channel: OutputId) {
  const [upcoming, setUpcoming] = useState<OccurrenceSummary[]>([]);
  useEffect(() => {
    fetch(getApiUrl(occurrencesPath(channel, new Date())), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : []))
      .then((data: OccurrenceSummary[]) => setUpcoming(upcomingOnly(data, 3)))
      .catch((err) => {
        console.warn("Lecture des prochains cours impossible", err);
        setUpcoming([]);
      });
  }, [channel]);
  return upcoming;
}

export function useDashboardData(channel: OutputId) {
  const { items: videos } = useApiList<VideoSummary>("/videos?sort_by=imported_at&order=desc");
  const { items: playlists } = useApiList<PlaylistSummary>("/playlists");
  const { items: backgrounds } = useApiList<BackgroundSummary>("/backgrounds");
  const upcoming = useUpcoming(channel);
  const { data, set: setInterrupted } = useApiResource<InterruptedState | null>(`/playback/interrupted?channel=${channel}`, INTERRUPTED_EVENTS);
  const interrupted = data ?? null;
  const [resuming, setResuming] = useState(false);

  const resume = async () => {
    setResuming(true);
    try {
      const res = await fetch(getApiUrl(`/playback/interrupted/resume?channel=${channel}`), { method: "POST" });
      if (res.ok) setInterrupted(null);
    } finally {
      setResuming(false);
    }
  };

  const dismiss = async () => {
    await fetch(getApiUrl(`/playback/interrupted?channel=${channel}`), { method: "DELETE" });
    setInterrupted(null);
  };

  return { videos, playlists, upcoming, backgrounds, interrupted, resuming, resume, dismiss };
}

export type DashboardData = ReturnType<typeof useDashboardData>;

export function setDisplayOutput(channel: string, mode: string) {
  fetch(getApiUrl(`/outputs/${channel}/mode`), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mode }),
  }).catch((err) => console.warn(`Changement du mode de la sortie ${channel} impossible`, err));
}
