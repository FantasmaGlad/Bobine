"use client";

import { useEffect, useRef, useState } from "react";

import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { fetchSettings } from "@/lib/settings/payload";
import { useApiList } from "@/lib/api/useApiResource";
import { useUploadManager } from "@/lib/uploads/UploadManager";
import type { ShowToast } from "@/lib/ui/useToast";

import type { AudioCourseSummary, BackgroundOption } from "./types";

function useCourseBackgrounds() {
  const { items: backgrounds } = useApiList<BackgroundOption>("/backgrounds");
  const [defaultBackgroundId, setDefaultBackgroundId] = useState<number | null>(null);
  useEffect(() => {
    fetchSettings().then((data) => {
      if (data && typeof data.default_coach_background_id === "number") setDefaultBackgroundId(data.default_coach_background_id);
    });
  }, []);
  const defaultBackground = defaultBackgroundId ? backgrounds.find((b) => b.id === defaultBackgroundId) ?? null : null;
  return { backgrounds, defaultBackground };
}

export function useAudioCourses(showToast: ShowToast) {
  const { t } = useAppSettings();
  const { items: courses, setItems: setCourses, loaded, failure, reload: fetchCourses } = useApiList<AudioCourseSummary>("/audio");
  const { items: programs, reload: fetchPrograms } = useApiList<string>("/audio/programs");
  const { uploads } = useUploadManager();
  const seenDoneIds = useRef<Set<string>>(new Set());
  const loading = !loaded;

  useEffect(() => {
    if (failure) showToast(t(failure === "http" ? "audio.fetchError" : "audio.connectionError"), "error");
  }, [failure, showToast, t]);

  const { backgrounds, defaultBackground } = useCourseBackgrounds();

  useEffect(() => {
    const newlyDone = uploads.filter((u) => (u.kind === "audio_files" || u.kind === "audio_zip") && u.status === "done" && !seenDoneIds.current.has(u.id));
    if (newlyDone.length === 0) return;
    newlyDone.forEach((u) => seenDoneIds.current.add(u.id));
    void fetchCourses();
    void fetchPrograms();
  }, [uploads, fetchCourses, fetchPrograms]);

  const refresh = () => {
    void fetchCourses();
    void fetchPrograms();
  };

  return { courses, setCourses, loading, backgrounds, programs, defaultBackground, refresh };
}

export type AudioCourses = ReturnType<typeof useAudioCourses>;
