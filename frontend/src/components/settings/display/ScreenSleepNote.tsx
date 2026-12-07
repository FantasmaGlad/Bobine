"use client";

import React, { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { getApiUrl } from "@/lib/api/apiUrl";
import { screenSleepMessage, type ScreenSleepInfo } from "./screenSleep";

export default function ScreenSleepNote({ style }: { style: React.CSSProperties }) {
  const { t } = useAppSettings();
  const [info, setInfo] = useState<ScreenSleepInfo | null>(null);

  useEffect(() => {
    fetch(getApiUrl("/settings/screen-sleep"), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then(setInfo)
      .catch(() => setInfo(null));
  }, []);

  if (!info?.supported) return null;
  const { key, duration } = screenSleepMessage(info);
  const warn = info.status === "action";
  return (
    <div style={style} role={warn ? "alert" : undefined}>
      <div style={{ color: warn ? "var(--danger-text)" : "var(--accent-text)", marginTop: "1px", flexShrink: 0 }}>
        <Icon name={warn ? "warning" : "info"} size={20} />
      </div>
      <div style={{ fontSize: "0.85rem", color: "var(--text-muted)", lineHeight: 1.5 }}>
        <div style={{ fontWeight: 700, color: "var(--text-main)" }}>{t("settingsPage.screenSleepTitle")}</div>
        <p style={{ margin: "2px 0 0" }}>{t(key, { duration })}</p>
        <p style={{ margin: "4px 0 0" }}>{t("settingsPage.screenSleepTv")}</p>
      </div>
    </div>
  );
}
