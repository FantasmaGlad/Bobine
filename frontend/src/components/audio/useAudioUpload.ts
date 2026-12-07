"use client";

import React, { useState } from "react";

import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { isArchiveName } from "@/lib/media/mediaFiles";
import { proposeNames } from "@/lib/media/mediaNames";
import { useUploadManager } from "@/lib/uploads/UploadManager";
import type { ShowToast } from "@/lib/ui/useToast";

import { collectDroppedAudioFiles, folderOf, guessCourseName, isAudioFile, type CourseName } from "./files";

export type UploadMode = "files" | "zip";

function missingField(title: string, mode: UploadMode, files: File[], zip: File | null): string | null {
  if (!title.trim()) return "audio.titleRequiredWarning";
  if (mode === "files" && files.length === 0) return "audio.selectMp3Warning";
  if (mode === "zip" && !zip) return "audio.selectZipWarning";
  return null;
}

function useAudioDropZone(mode: UploadMode, select: (list: FileList | File[] | null, folderHint?: string | null) => void) {
  const [dragActive, setDragActive] = useState(false);
  const onDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(e.type === "dragenter" || e.type === "dragover");
  };
  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (mode === "zip") return select(e.dataTransfer.files);
    collectDroppedAudioFiles(e.dataTransfer).then(({ files: dropped, folderName }) => select(dropped, folderName));
  };
  return { dragActive, onDrag, onDrop };
}

export function useAudioUpload(programs: string[], showToast: ShowToast) {
  const { t } = useAppSettings();
  const { addUploads } = useUploadManager();
  const [mode, setMode] = useState<UploadMode>("files");
  const [files, setFiles] = useState<File[]>([]);
  const [zip, setZip] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [program, setProgram] = useState("");
  const [release, setRelease] = useState("");
  const [open, setOpen] = useState(false);

  const adopt = (name: CourseName) => {
    setTitle(name.title);
    if (!program && name.program) setProgram(name.program);
    if (!release && name.release) setRelease(name.release);
  };

  const select = (list: FileList | File[] | null, folderHint?: string | null) => {
    if (!list || list.length === 0) return;
    const all = Array.from(list);
    if (mode === "zip") {
      const archive = all.find((f) => isArchiveName(f.name)) || all[0];
      setZip(archive);
      void proposeNames("audio", [archive.name]).then(([name]) => adopt(name));
      return;
    }
    const audio = all.filter(isAudioFile);
    setFiles(audio);
    if (audio.length && !title) void guessCourseName(audio, folderHint || folderOf(audio[0]), programs, t("audio.newCourseFallback")).then(adopt);
  };

  const { dragActive, onDrag, onDrop } = useAudioDropZone(mode, select);

  const reset = () => {
    setFiles([]);
    setZip(null);
    setTitle("");
    setRelease("");
  };

  const submit = () => {
    const warning = missingField(title, mode, files, zip);
    if (warning) return showToast(t(warning), "warning");
    const common = { title: title.trim(), program, release };
    if (mode === "zip" && zip) addUploads([{ kind: "audio_zip", file: zip, ...common }]);
    else addUploads([{ kind: "audio_files", files, ...common }]);
    reset();
  };

  const visible = open || dragActive || files.length > 0 || zip !== null;

  return { mode, setMode, files, zip, title, setTitle, program, setProgram, release, setRelease, dragActive, visible, toggle: () => setOpen((v) => !v), select, onDrag, onDrop, reset, submit };
}

export type AudioUpload = ReturnType<typeof useAudioUpload>;
