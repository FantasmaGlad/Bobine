import { pushNativeRemoteToNative } from "../settings/nativeBridge.ts";
import { GAMEPAD_DIRECTIONS, type RemoteBindings } from "./bindings/remoteBindings.ts";
import { BROWSER_TIMERS, subscribeServerEvents, type ServerListener, type ServerMessage, type Timers } from "../server/serverBus.ts";
import type { Fire } from "./dispatch.ts";
import { REPEAT_DELAY_MS, REPEAT_RATE_MS } from "./repeat.ts";

export const NATIVE_HOLD_LIMIT_MS = 30_000;
export const NATIVE_INPUT_EVENT = "bobine:native-input";
const MAX_REPEATS = Math.ceil((NATIVE_HOLD_LIMIT_MS - REPEAT_DELAY_MS) / REPEAT_RATE_MS);

export interface NativeInput {
  source: string;
  state: "press" | "repeat" | "release";
}

type Subscribe = (listener: ServerListener) => () => void;

export function readNativeInput(message: ServerMessage): NativeInput | null {
  const { event, source, state } = message;
  if (event !== "native_input" || typeof source !== "string") return null;
  if (state !== "press" && state !== "repeat" && state !== "release") return null;
  return { source, state };
}

export function subscribeWindowInputs(listener: ServerListener, target: EventTarget = window): () => void {
  const onInput = (event: Event) => {
    const detail = (event as CustomEvent<unknown>).detail;
    if (detail && typeof detail === "object") listener(detail as ServerMessage);
  };
  target.addEventListener(NATIVE_INPUT_EVENT, onInput);
  return () => target.removeEventListener(NATIVE_INPUT_EVENT, onInput);
}

export function createNativeRemoteClaim(push: (enabled: boolean) => void) {
  let claims = 0;
  return function claim(): () => void {
    if (claims++ === 0) push(true);
    let released = false;
    return () => {
      if (released) return;
      released = true;
      if (--claims === 0) push(false);
    };
  };
}

export const claimNativeRemote = createNativeRemoteClaim(pushNativeRemoteToNative);

function repeatsWhileHeld(source: string): boolean {
  return source.startsWith("pad:") && Number(source.slice(4)) in GAMEPAD_DIRECTIONS;
}

export function listenNative(
  fire: Fire,
  bindings: () => RemoteBindings,
  subscribe: Subscribe = subscribeServerEvents,
  timers: Timers = BROWSER_TIMERS,
): () => void {
  const held = new Map<string, ReturnType<typeof setTimeout>>();
  const trigger = (source: string) => fire(bindings()[source], "native");

  const release = (source: string) => {
    const timer = held.get(source);
    if (timer !== undefined) timers.clear(timer);
    held.delete(source);
  };

  const repeat = (source: string, delay: number, left: number) => {
    held.set(source, timers.set(() => {
      trigger(source);
      if (left > 1) repeat(source, REPEAT_RATE_MS, left - 1);
      else held.delete(source);
    }, delay));
  };

  const stop = subscribe((message) => {
    const input = readNativeInput(message);
    if (!input) return;
    if (input.state === "release") {
      release(input.source);
      return;
    }
    if (input.state === "press") release(input.source);
    trigger(input.source);
    if (input.state === "press" && repeatsWhileHeld(input.source)) repeat(input.source, REPEAT_DELAY_MS, MAX_REPEATS);
  });

  return () => {
    stop();
    for (const source of [...held.keys()]) release(source);
  };
}
