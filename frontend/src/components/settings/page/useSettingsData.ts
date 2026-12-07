"use client";

import { useCallback, useEffect, useState } from "react";
import { fetchSettings } from "@/lib/settings/payload";
import { useServerEvent } from "@/lib/server/useServerEvent";
import type { SettingsData } from "../types";

export function useSettingsData() {
  const [data, setData] = useState<SettingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshingNetwork, setRefreshingNetwork] = useState(false);
  const refreshSettings = useCallback(() => fetchSettings<SettingsData>()
    .then((d) => {
      if (d) setData(d);
    })
    .finally(() => setLoading(false)), []);

  const refreshNetwork = () => {
    setRefreshingNetwork(true);
    void refreshSettings().finally(() => setRefreshingNetwork(false));
  };

  useEffect(() => {
    void refreshSettings();
  }, [refreshSettings]);
  useServerEvent("settings_saved", refreshSettings);

  return { data, setData, loading, refreshingNetwork, refreshNetwork };
}
