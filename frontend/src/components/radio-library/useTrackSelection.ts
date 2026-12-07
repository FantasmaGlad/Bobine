"use client";

import { useState } from "react";

import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { getApiUrl } from "@/lib/api/apiUrl";
import type { ShowToast } from "@/lib/ui/useToast";

import { fetchJson, sendJson } from "./api";
import { mergedIds, tagStateOf, toggledAll, toggledSet } from "./selectionOps";
import type { PlaylistDetail, RadioTrack } from "./types";

function useBulkTrackActions(
  targets: () => RadioTrack[],
  selected: Set<number>,
  setMenu: (menu: null | "tag" | "playlist") => void,
  showToast: ShowToast,
  refreshAll: () => void,
) {
  const { t } = useAppSettings();
  const applyTag = async (name: string, add: boolean) => {
    await Promise.all(targets().map((tr) => {
      if (add === tr.tags.includes(name)) return Promise.resolve();
      const tags = add ? [...tr.tags, name] : tr.tags.filter((x) => x !== name);
      return sendJson(`/radio/tracks/${tr.id}`, "PUT", { tags });
    }));
    showToast(t("radioLibrary.tagsAppliedToast"));
    refreshAll();
  };

  const addToPlaylist = async (playlistId: number) => {
    const detail = await fetchJson<PlaylistDetail | null>(`/radio/playlists/${playlistId}`, null);
    if (!detail) {
      showToast(t("radioLibrary.playlistError"), "error");
      return;
    }
    const merged = mergedIds(detail.items.map((i) => i.track.id), selected);
    try {
      const res = await sendJson(`/radio/playlists/${playlistId}`, "PUT", { name: detail.name, track_ids: merged });
      if (!res.ok) throw new Error();
      showToast(t("radioLibrary.bulkAddedToPlaylistToast"));
      setMenu(null);
      refreshAll();
    } catch {
      showToast(t("radioLibrary.playlistError"), "error");
    }
  };

  return { applyTag, addToPlaylist };
}

export function useTrackSelection(tracks: RadioTrack[], showToast: ShowToast, refreshAll: () => void) {
  const { t } = useAppSettings();
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [menu, setMenu] = useState<null | "tag" | "playlist">(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const toggle = (id: number) => setSelected((prev) => toggledSet(prev, id));

  const clear = () => {
    setSelected(new Set());
    setMenu(null);
  };

  const toggleAll = (ids: number[]) => {
    const all = ids.length > 0 && ids.every((id) => selected.has(id));
    setSelected((prev) => toggledAll(prev, ids, all));
  };

  const targets = () => tracks.filter((tr) => selected.has(tr.id));

  const tagState = (name: string) => tagStateOf(targets(), name);

  const { applyTag, addToPlaylist } = useBulkTrackActions(targets, selected, setMenu, showToast, refreshAll);

  const remove = async () => {
    const ids = Array.from(selected);
    const responses = await Promise.all(ids.map((id) => fetch(getApiUrl(`/radio/tracks/${id}`), { method: "DELETE" }).catch(() => null)));
    const deleted = responses.filter((res) => res?.ok).length;
    if (deleted === 0) showToast(t("radioLibrary.deleteError"), "error");
    else showToast(t("radioLibrary.bulkDeletedToast", { count: deleted }), deleted < ids.length ? "error" : "success");
    setConfirmDelete(false);
    clear();
    refreshAll();
  };

  return { selected, menu, setMenu, confirmDelete, setConfirmDelete, toggle, clear, toggleAll, tagState, applyTag, addToPlaylist, remove };
}

export type TrackSelection = ReturnType<typeof useTrackSelection>;
