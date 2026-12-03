"use client";

import { useCallback, useEffect, useState } from "react";

import { getApiUrl } from "@/lib/apiUrl";
import type { OutputId } from "@/lib/outputs";
import { useServerEvent } from "@/lib/useServerEvent";

import { occurrencesPath, upcomingOnly } from "@/lib/upcoming";
import type { BackgroundSummary, InterruptedState, OccurrenceSummary, PlaylistSummary, VideoSummary } from "./types";


function loadList<T>(path: string, set: (items: T[]) => void) {
  fetch(getApiUrl(path), { cache: "no-store" })
    .then((res) => (res.ok ? res.json() : []))
    .then(set)
    .catch((err) => {
      console.warn(`Lecture de ${path} impossible`, err);
      set([]);
    });
}

export function useDashboardData(channel: OutputId) {
  const [videos, setVideos] = useState<VideoSummary[]>([]);
  const [playlists, setPlaylists] = useState<PlaylistSummary[]>([]);
  const [upcoming, setUpcoming] = useState<OccurrenceSummary[]>([]);
  const [backgrounds, setBackgrounds] = useState<BackgroundSummary[]>([]);
  const [interrupted, setInterrupted] = useState<InterruptedState | null>(null);
  const [resuming, setResuming] = useState(false);

  const fetchInterrupted = useCallback(() => {
    fetch(getApiUrl(`/playback/interrupted?channel=${channel}`), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then(setInterrupted)
      .catch((err) => {
        console.warn("Lecture du cours interrompu impossible", err);
        setInterrupted(null);
      });
  }, [channel]);

  useEffect(() => {
    loadList<OccurrenceSummary>(occurrencesPath(channel, new Date()), (data) => setUpcoming(upcomingOnly(data, 3)));
    loadList("/backgrounds", setBackgrounds);
    loadList("/videos?sort_by=imported_at&order=desc", setVideos);
    loadList("/playlists", setPlaylists);
    fetchInterrupted();
  }, [channel, fetchInterrupted]);
  useServerEvent("interrupted_change", (message) => {
    if (message.channel === channel) fetchInterrupted();
  });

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
