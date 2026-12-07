"use client";

import React, { useState } from "react";

import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { formatCleanDescription } from "@/lib/media/formatDescription";
import { isArchiveName, partitionVideoFiles } from "@/lib/media/mediaFiles";
import { proposeNames } from "@/lib/media/mediaNames";
import { useUploadManager } from "@/lib/uploads/UploadManager";
import type { PendingUploadSpec } from "@/lib/uploads/types";
import type { ShowToast } from "@/lib/ui/useToast";

import type { PendingSpec } from "./types";

async function specsFor(files: File[], subtitles: File[]): Promise<PendingSpec[]> {
  const names = await proposeNames("video", files.map((file) => file.name));
  return files.map((file, index) => {
    const { title, program, release } = names[index];
    const baseStem = file.name.substring(0, file.name.lastIndexOf(".")).toLowerCase();
    const matched = subtitles.filter((sub) => sub.name.toLowerCase().startsWith(baseStem) || files.length === 1);
    return { key: Math.random().toString(36).slice(2), kind: "video" as const, file, title, program, release, description: "", subtitles: matched };
  });
}

function useVideoDropZone(accept: (files: File[]) => void) {
  const [dragActive, setDragActive] = useState(false);
  const onDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") setDragActive(true);
    else if (e.type === "dragleave") setDragActive(false);
  };
  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    accept(Array.from(e.dataTransfer.files));
  };
  return { dragActive, onDrag, onDrop };
}

export function useLibraryUploads(showToast: ShowToast) {
  const { t } = useAppSettings();
  const { addUploads } = useUploadManager();
  const [specs, setSpecs] = useState<PendingSpec[]>([]);

  const attachSubtitles = (subtitles: File[]) => {
    setSpecs((prev) => {
      if (prev.length === 0) {
        showToast(t("library.subtitleNeedsVideo"), "warning");
        return prev;
      }
      const [first, ...rest] = prev;
      return [{ ...first, subtitles: [...(first.subtitles ?? []), ...subtitles] }, ...rest];
    });
    showToast(t("library.subtitlesAttached", { count: subtitles.length }), "success");
  };

  const accept = (all: File[]) => {
    const archives = all.filter((f) => isArchiveName(f.name));
    if (archives.length > 0) addUploads(archives.map((file) => ({ kind: "video_zip" as const, file, title: file.name })));
    const { accepted, subtitles, rejected } = partitionVideoFiles(all.filter((f) => !isArchiveName(f.name)));
    if (accepted.length > 0) void specsFor(accepted, subtitles).then((added) => setSpecs((prev) => [...prev, ...added]));
    else if (subtitles.length > 0) attachSubtitles(subtitles);
    if (rejected.length > 0) {
      const names = rejected.slice(0, 3).map((f) => f.name).join(", ") + (rejected.length > 3 ? "…" : "");
      showToast(t("library.unsupportedFiles", { count: rejected.length, names }), "warning");
    }
  };

  const { dragActive, onDrag, onDrop } = useVideoDropZone(accept);

  const onFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? []);
    if (files.length > 0) accept(files);
    e.target.value = "";
  };

  const update = (key: string, patch: Partial<PendingUploadSpec>) => setSpecs((prev) => prev.map((s) => (s.key === key ? { ...s, ...patch } : s)));
  const remove = (key: string) => setSpecs((prev) => prev.filter((s) => s.key !== key));

  const submit = () => {
    if (specs.length === 0) return;
    addUploads(specs.map(({ file, title, program, release, description, subtitles }) => ({
      kind: "video" as const, file, title, program, release, description: formatCleanDescription(description) || undefined, subtitles,
    })));
    setSpecs([]);
  };

  return { specs, dragActive, onDrag, onDrop, onFileChange, update, remove, submit, clear: () => setSpecs([]) };
}
