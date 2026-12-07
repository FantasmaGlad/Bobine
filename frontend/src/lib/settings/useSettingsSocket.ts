import { useEffect } from "react";
import { clearCachesAndReload } from "@/lib/api/cacheReload";
import { subscribeServerEvents, type ServerMessage } from "@/lib/server/serverBus";
import { readLook, type SettingsPatch } from "./payload";
import type { WiredDisplayMode } from "./types";

interface SettingsSocketHandlers {
  apply: (patch: SettingsPatch) => void;
  refetch: () => void;
}

function handleMessage(parsed: ServerMessage, boot: { id: string | null }, handlers: SettingsSocketHandlers) {
  if (parsed.event === "boot_id") {
    if (boot.id === null) boot.id = parsed.boot_id as string;
    else if (boot.id !== parsed.boot_id) void clearCachesAndReload();
    else handlers.refetch();
    return;
  }
  if (parsed.event === "settings_change") handlers.apply({ ...readLook(parsed), logoChanged: typeof parsed.has_custom_logo === "boolean" });
  if (parsed.event === "display_mode_change") {
    const mode = parsed.mode || parsed.wired_display_mode;
    if (mode === "dual_screen" || mode === "headless") handlers.apply({ wiredDisplayMode: mode as WiredDisplayMode });
    handlers.refetch();
  }
}

export function useSettingsSocket(handlers: SettingsSocketHandlers) {
  const { apply, refetch } = handlers;
  useEffect(() => {
    const boot = { id: null as string | null };
    return subscribeServerEvents((message) => handleMessage(message, boot, { apply, refetch }));
  }, [apply, refetch]);
}
