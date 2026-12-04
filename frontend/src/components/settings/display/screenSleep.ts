export type ScreenSleepStatus = "ok" | "auto" | "action";

export interface ScreenSleepInfo {
  supported: boolean;
  turn_off_after_minutes: number | null;
  status: ScreenSleepStatus;
}

const MESSAGE: Record<ScreenSleepStatus, string> = {
  ok: "settingsPage.screenSleepOk",
  auto: "settingsPage.screenSleepAuto",
  action: "settingsPage.screenSleepAction",
};

export function screenSleepDuration(minutes: number | null): string {
  if (!minutes) return "";
  if (minutes % 60 === 0) return `${minutes / 60} h`;
  if (minutes > 60) return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
  return `${minutes} min`;
}

export function screenSleepMessage(info: ScreenSleepInfo): { key: string; duration: string } {
  return { key: MESSAGE[info.status], duration: screenSleepDuration(info.turn_off_after_minutes) };
}
