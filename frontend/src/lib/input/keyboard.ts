import { keyBinding } from "./bindings/remoteBindings.ts";
import { currentRemoteBindings } from "./bindings/remoteBindingsStore.ts";
import type { Fire } from "./dispatch.ts";

function isTextTarget(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  return Boolean(el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.isContentEditable));
}

export function listenKeyboard(fire: Fire): () => void {
  const onKeyDown = (e: KeyboardEvent) => {
    if (isTextTarget(e.target)) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (fire(keyBinding(currentRemoteBindings(), e.key, e.keyCode), "browser")) e.preventDefault();
  };
  window.addEventListener("keydown", onKeyDown);
  return () => window.removeEventListener("keydown", onKeyDown);
}
