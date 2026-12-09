"use client";
import React, { useEffect, useState } from "react";
import Icon from "@/components/Icon";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { getApiUrl } from "@/lib/api/apiUrl";
import { requestJson } from "@/lib/api/apiRequest";
import type { ShowToast } from "@/lib/ui/useToast";

interface NoticeState {
  id: string;
  title: string;
  enabled: boolean;
  default: boolean;
}

export default function NotificationsSection({ hidden, showToast }: { hidden: boolean; showToast: ShowToast }) {
  const { t } = useAppSettings();
  const [events, setEvents] = useState<NoticeState[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let alive = true;
    void requestJson<NoticeState[]>(getApiUrl("/notifications/events")).then((result) => {
      if (!alive) return;
      if (result.ok) setEvents(result.data);
      else setFailed(true);
    });
    return () => { alive = false; };
  }, []);

  const toggle = async (id: string, enabled: boolean) => {
    const result = await requestJson<NoticeState>(getApiUrl(`/notifications/events/${id}`), { method: "PUT", body: { enabled } });
    if (result.ok) setEvents((current) => current.map((event) => (event.id === id ? result.data : event)));
    else showToast(result.error.message || String(result.error.status), "error");
  };

  return (
    <section className="live-block" id="section-notifications" hidden={hidden}>
      <h3><Icon name="notifications" size={18} /> {t("settingsPage.notifications.title")}</h3>
      <p className="settings-hint" style={{ marginTop: 0 }}>{t(failed ? "settingsPage.notifications.loadError" : "settingsPage.notifications.hint")}</p>
      {events.map((event) => (
        <label className="settings-toggle-row" key={event.id}>
          <input type="checkbox" checked={event.enabled} onChange={(change) => void toggle(event.id, change.target.checked)} />
          <span>{event.title}</span>
        </label>
      ))}
    </section>
  );
}
