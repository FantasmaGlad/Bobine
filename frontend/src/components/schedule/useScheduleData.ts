"use client";

import { useEffect, useMemo } from "react";

import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { addDays, isSameLocalDay, type ChannelValue, type Occurrence, type PlaylistSummary, type RadioPlaylistSummary, type VideoSummary } from "@/lib/schedule/scheduleTime";
import { useApiList, useApiResource } from "@/lib/api/useApiResource";
import type { ShowToast } from "@/lib/ui/useToast";

const byRunAt = (a: Occurrence, b: Occurrence) => new Date(a.run_at).getTime() - new Date(b.run_at).getTime();

export function useScheduleCatalog() {
  const { items: videos } = useApiList<VideoSummary>("/videos?sort_by=imported_at&order=desc");
  const { items: playlists } = useApiList<PlaylistSummary>("/playlists");
  const { items: radioPlaylists } = useApiList<RadioPlaylistSummary>("/radio/playlists");
  return { videos, playlists, radioPlaylists };
}

export type ScheduleCatalog = ReturnType<typeof useScheduleCatalog>;

export function useOutputMode(channel: ChannelValue) {
  const { data } = useApiResource<{ mode?: unknown }>(`/outputs/${channel}`);
  return typeof data?.mode === "string" ? data.mode : null;
}

export function useOccurrences(weekStart: Date, channel: ChannelValue, showToast: ShowToast) {
  const { t } = useAppSettings();
  const weekEnd = useMemo(() => addDays(weekStart, 7), [weekStart]);
  const weekDays = useMemo(() => Array.from({ length: 7 }, (_, i) => addDays(weekStart, i)), [weekStart]);
  const params = new URLSearchParams({ start: weekStart.toISOString(), end: weekEnd.toISOString(), channel });
  const { items: occurrences, loaded, failure, reload: refresh } = useApiList<Occurrence>(`/schedule/occurrences?${params.toString()}`);
  const loading = !loaded;

  useEffect(() => {
    if (failure) showToast(t(failure === "http" ? "schedule.fetchError" : "schedule.fetchNetworkError"), "error");
  }, [failure, showToast, t]);

  const byDay = useMemo(
    () => weekDays.map((day) => occurrences.filter((o) => isSameLocalDay(new Date(o.run_at), day)).sort(byRunAt)),
    [occurrences, weekDays]
  );

  return { occurrences, loading, weekDays, weekEnd, byDay, refresh };
}
