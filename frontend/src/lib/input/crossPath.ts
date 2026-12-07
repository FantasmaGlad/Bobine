import type { RemoteAction } from "./bindings/remoteBindings.ts";

export const CROSS_PATH_WINDOW_MS = 150;

export type InputPath = "browser" | "native";

export function createCrossPathGate(windowMs = CROSS_PATH_WINDOW_MS) {
  const last = new Map<RemoteAction, { path: InputPath; at: number }>();
  return function allows(action: RemoteAction, path: InputPath, now: number): boolean {
    const previous = last.get(action);
    if (previous && previous.path !== path && now - previous.at < windowMs) return false;
    last.set(action, { path, at: now });
    return true;
  };
}
