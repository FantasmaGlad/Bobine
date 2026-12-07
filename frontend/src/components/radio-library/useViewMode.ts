"use client";

import { useClientChoice } from "@/lib/ui/useClientSnapshot";
import { readLocal, writeLocal } from "@/lib/api/localStore";

import type { ViewMode } from "./types";

const STORAGE_KEY = "bobine.radioLibrary.view";

function readStoredMode(): ViewMode | null {
  const stored = readLocal(STORAGE_KEY);
  return stored === "grid" || stored === "list" ? stored : null;
}

export function useViewMode() {
  const [mode, setMode] = useClientChoice<ViewMode>(readStoredMode, "grid");

  const choose = (next: ViewMode) => {
    setMode(next);
    writeLocal(STORAGE_KEY, next);
  };

  return [mode, choose] as const;
}
