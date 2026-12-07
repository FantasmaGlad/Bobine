import { parseApiError } from "../api/apiError.ts";

export function scheduleSaveError(body: unknown, t: (key: string) => string): string {
  const error = parseApiError(0, body);
  if (error.code === "schedule_overlap") return t("schedule.radioOverlapError");
  return error.message || t("schedule.saveError");
}
