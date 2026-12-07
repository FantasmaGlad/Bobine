import { useCallback, useEffect, useState } from "react";
import { getApiUrl } from "@/lib/api/apiUrl";
import { useServerEvent } from "@/lib/server/useServerEvent";
import { type UpdateStatus } from "./updateStatus";

export function useUpdateStatus() {
  const [status, setStatus] = useState<UpdateStatus | null>(null);

  const applyStatus = useCallback((data: UpdateStatus | null | undefined) => {
    if (!data || !data.step) return;
    setStatus(data);
  }, []);

  const acknowledge = useCallback(() => {
    setStatus((prev) => (prev ? { ...prev, acknowledged_started_at: prev.started_at } : prev));
    fetch(getApiUrl("/updates/acknowledge"), { method: "POST" }).catch(() => {});
  }, []);

  useEffect(() => {
    fetch(getApiUrl("/updates/status"), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then(applyStatus)
      .catch(() => {});
  }, [applyStatus]);

  useServerEvent("update_progress", (message) => applyStatus(message as unknown as UpdateStatus));

  return { status, acknowledge };
}
