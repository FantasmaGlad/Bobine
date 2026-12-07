"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";

import { getApiUrl } from "@/lib/api/apiUrl";
import { useApiList } from "@/lib/api/useApiResource";
import { useUploadManager } from "@/lib/uploads/UploadManager";

import type { AlbumEntry, ArtistEntry, PlaylistSummary, RadioTrack, TagEntry } from "./types";

const isRadioUpload = (kind: string) => kind === "radio_files" || kind === "radio_zip";

export function useRadioCatalog() {
  const tracks = useApiList<RadioTrack>("/radio/tracks");
  const playlists = useApiList<PlaylistSummary>("/radio/playlists");
  const artists = useApiList<ArtistEntry>("/radio/artists");
  const albums = useApiList<AlbumEntry>("/radio/albums");
  const tags = useApiList<TagEntry>("/radio/tags");
  const loading = !(tracks.loaded && playlists.loaded && artists.loaded && albums.loaded && tags.loaded);
  const [coverVersion, setCoverVersion] = useState(0);
  const { uploads } = useUploadManager();
  const seenDoneIds = useRef<Set<string>>(new Set());

  const refreshAll = () => Promise.all([tracks.reload(), playlists.reload(), artists.reload(), albums.reload(), tags.reload()]).then(() => undefined);
  const reloadCatalog = useEffectEvent(refreshAll);
  const refreshPlaylists = playlists.reload;

  useEffect(() => {
    const newlyDone = uploads.filter((u) => isRadioUpload(u.kind) && u.status === "done" && !seenDoneIds.current.has(u.id));
    if (newlyDone.length === 0) return;
    newlyDone.forEach((u) => seenDoneIds.current.add(u.id));
    void reloadCatalog();
  }, [uploads]);

  const coverUrl = (id: number) => `${getApiUrl(`/radio/tracks/${id}/cover`)}?v=${coverVersion}`;
  const bumpCovers = () => setCoverVersion((v) => v + 1);

  return { tracks: tracks.items, playlists: playlists.items, artists: artists.items, albums: albums.items, tags: tags.items, loading, refreshAll, refreshPlaylists, coverUrl, bumpCovers };
}

export type RadioCatalog = ReturnType<typeof useRadioCatalog>;
