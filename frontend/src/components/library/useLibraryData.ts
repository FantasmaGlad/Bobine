"use client";

import React, { useEffect, useRef, useState } from "react";

import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { singleFlight } from "@/lib/api/singleFlight";
import { NO_EVENTS, useApiList } from "@/lib/api/useApiResource";
import { useUploadManager } from "@/lib/uploads/UploadManager";
import { usePlaybackSocket } from "@/lib/playback/usePlaybackSocket";
import type { ShowToast } from "@/lib/ui/useToast";

import type { LibraryFilters } from "./LibraryToolbar";
import type { Video } from "./types";

function videosQuery(filters: LibraryFilters): string {
  const query = new URLSearchParams();
  if (filters.search) query.append("search", filters.search);
  if (filters.program) query.append("program", filters.program);
  if (filters.release) query.append("release", filters.release);
  query.append("sort_by", filters.sortBy);
  query.append("order", "desc");
  return query.toString();
}

function sortedPrograms(programs: string[], videos: Video[]): string[] {
  const set = new Set<string>(programs);
  for (const v of videos) if (v.program) set.add(v.program);
  return Array.from(set).sort((a, b) => a.localeCompare(b, "fr", { sensitivity: "base" }));
}

function useVideoFetch(query: string, showToast: ShowToast) {
  const { t } = useAppSettings();
  const [searches] = useState(singleFlight);
  const { items: videos, setItems: setVideos, loaded, failure, reload: fetchVideos } = useApiList<Video>(`/videos?${query}`, NO_EVENTS, searches);
  useEffect(() => {
    if (failure) showToast(t(failure === "http" ? "library.fetchError" : "library.connectionError"), "error");
  }, [failure, showToast, t]);
  return { videos, setVideos, loading: !loaded, fetchVideos };
}

export function useLibraryData(filters: LibraryFilters, showToast: ShowToast) {
  const { videos, setVideos, loading, fetchVideos } = useVideoFetch(videosQuery(filters), showToast);
  const { items: programs, reload: fetchPrograms } = useApiList<string>("/videos/programs");
  const { items: playlists } = useApiList<{ id: number; name: string }>("/playlists");
  const { uploads } = useUploadManager();
  const { libraryVersion } = usePlaybackSocket();
  const seenDoneIds = useRef<Set<string>>(new Set());

  useEffect(() => {
    const newlyDone = uploads.filter(
      (u) => (u.kind === "video" || u.kind === "video_zip") && u.status === "done" && !seenDoneIds.current.has(u.id)
    );
    if (newlyDone.length === 0) return;
    newlyDone.forEach((u) => seenDoneIds.current.add(u.id));
    void fetchVideos();
  }, [uploads, fetchVideos]);

  useEffect(() => {
    if (libraryVersion === 0) return;
    void fetchVideos();
    void fetchPrograms();
  }, [libraryVersion, fetchVideos, fetchPrograms]);

  const suggestions = React.useMemo(() => videos.flatMap((v) => (v.program ? [v.title, v.program] : [v.title])), [videos]);
  const availablePrograms = React.useMemo(() => sortedPrograms(programs, videos), [programs, videos]);

  return { videos, setVideos, loading, playlists, suggestions, availablePrograms, fetchVideos, fetchPrograms };
}
