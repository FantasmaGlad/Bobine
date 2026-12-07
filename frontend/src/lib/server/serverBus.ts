import { getPlaybackWsUrl } from "../api/apiUrl.ts";
import { readSocketMessage } from "./socketMessage.ts";

export type ServerMessage = Record<string, unknown>;
export type ServerListener = (message: ServerMessage) => void;

export interface Timers {
  set: (run: () => void, ms: number) => ReturnType<typeof setTimeout>;
  clear: (timer: ReturnType<typeof setTimeout>) => void;
}

const FIRST_RETRY_MS = 1000;
const MAX_RETRY_MS = 3000;
const IDLE_CLOSE_MS = 1000;
export const BROWSER_TIMERS: Timers = { set: (run, ms) => setTimeout(run, ms), clear: (timer) => clearTimeout(timer) };

export function createServerBus(open: () => WebSocket, timers: Timers = BROWSER_TIMERS) {
  const listeners = new Set<ServerListener>();
  let socket: WebSocket | null = null;
  let retry: ReturnType<typeof setTimeout> | null = null;
  let idle: ReturnType<typeof setTimeout> | null = null;
  let delay = FIRST_RETRY_MS;
  let boot: ServerMessage | null = null;

  const deliver = (ws: WebSocket, message: ServerMessage) => {
    if (message.event === "ping") {
      ws.send(JSON.stringify({ command: "pong" }));
      return;
    }
    if (message.event === "boot_id") boot = message;
    for (const listener of [...listeners]) listener(message);
  };

  const connect = () => {
    retry = null;
    const ws = open();
    socket = ws;
    ws.onopen = () => {
      delay = FIRST_RETRY_MS;
      ws.send(JSON.stringify({ command: "subscribe", params: { channels: [] } }));
    };
    ws.onmessage = (event) => readSocketMessage(event.data, "Message WebSocket du serveur invalide", (message) => deliver(ws, message));
    ws.onclose = () => {
      if (socket !== ws) return;
      socket = null;
      if (listeners.size === 0) return;
      retry = timers.set(connect, delay);
      delay = Math.min(delay * 2, MAX_RETRY_MS);
    };
    ws.onerror = () => ws.close();
  };

  const shutdown = () => {
    idle = null;
    if (listeners.size > 0) return;
    if (retry !== null) timers.clear(retry);
    retry = null;
    const ws = socket;
    socket = null;
    ws?.close();
  };

  return function subscribe(listener: ServerListener): () => void {
    listeners.add(listener);
    if (idle !== null) timers.clear(idle);
    idle = null;
    if (socket === null && retry === null) connect();
    else if (boot) listener(boot);
    return () => {
      listeners.delete(listener);
      if (listeners.size === 0 && idle === null) idle = timers.set(shutdown, IDLE_CLOSE_MS);
    };
  };
}

let shared: ReturnType<typeof createServerBus> | null = null;

export function subscribeServerEvents(listener: ServerListener): () => void {
  shared ??= createServerBus(() => new WebSocket(getPlaybackWsUrl([])));
  return shared(listener);
}
