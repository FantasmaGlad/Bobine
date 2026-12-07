import { clearCachesAndReload } from "@/lib/api/cacheReload";
import { parseDisplayOutput, type DisplayOutput } from "@/lib/outputs/displayChannel";
import { isOutputId, type OutputId } from "@/lib/outputs/outputs";
import { applyRemoteBindings } from "@/lib/input/bindings/remoteBindingsStore";
import type { ServerClockSync } from "@/lib/server/serverClockSync";
import { getApiUrl } from "@/lib/api/apiUrl";
import { readSocketMessage } from "@/lib/server/socketMessage";

const FIRST_RETRY_MS = 1000;
const MAX_RETRY_MS = 30000;
const PENDING_TTL_MS = 5000;
const PENDING_MAX = 10;

export interface PendingCommand {
  payload: string;
  queuedAt: number;
}

type Ref<T> = { current: T };

export function sendOrQueue(ws: WebSocket | null, pending: Ref<PendingCommand[]>, command: string, channel: string, params: Record<string, unknown>): void {
  const payload = JSON.stringify({ command, params: { channel, ...params, client_ts: Date.now() } });
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(payload);
    return;
  }
  pending.current.push({ payload, queuedAt: Date.now() });
  if (pending.current.length > PENDING_MAX) pending.current.shift();
}

export function flushPending(ws: WebSocket, pending: Ref<PendingCommand[]>): void {
  const now = Date.now();
  const fresh = pending.current.filter((p) => now - p.queuedAt < PENDING_TTL_MS);
  pending.current = [];
  for (const p of fresh) ws.send(p.payload);
}

export interface ControlContext {
  ws: WebSocket;
  clockSync: ServerClockSync;
  bootId: Ref<string | null>;
  setRole: (primary: boolean) => void;
  onPromoted: () => void;
  setDisplayOutput: (screen: OutputId, output: DisplayOutput) => void;
}

export function handleControlMessage(parsed: Record<string, unknown>, ctx: ControlContext): boolean {
  if (parsed.event === "ping") {
    ctx.ws.send(JSON.stringify({ command: "pong" }));
    return true;
  }
  if (ctx.clockSync.handleMessage(parsed)) return true;
  switch (parsed.event) {
    case "boot_id":
      if (ctx.bootId.current === null) ctx.bootId.current = parsed.boot_id as string;
      else if (ctx.bootId.current !== parsed.boot_id) void clearCachesAndReload();
      return true;
    case "kiosk_role":
      ctx.setRole(!!parsed.is_primary);
      return true;
    case "promoted_primary":
      ctx.onPromoted();
      return true;
    case "display_output": {
      const screen = isOutputId(parsed.channel) ? parsed.channel : null;
      const output = screen ? parseDisplayOutput(screen, parsed.output) : null;
      if (screen && output) ctx.setDisplayOutput(screen, output);
      return true;
    }
    case "inputs_change":
      applyRemoteBindings(parsed.bindings);
      return true;
    case "force_reload":
      void clearCachesAndReload();
      return true;
    default:
      return false;
  }
}

export interface LinkOptions {
  url: string;
  wsRef: Ref<WebSocket | null>;
  errorLabel: string;
  onOpen: (ws: WebSocket) => void;
  onReceive?: (ws: WebSocket) => void;
  onMessage: (ws: WebSocket, parsed: Record<string, unknown>) => void;
  onClosing: (ws: WebSocket) => void;
  onLost: () => void;
  onStop?: () => void;
}

export function openLink(options: LinkOptions): () => void {
  const { url, wsRef, errorLabel } = options;
  let cancelled = false;
  let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
  let retryDelay = FIRST_RETRY_MS;

  const connect = () => {
    if (cancelled) return;
    const ws = new WebSocket(url);
    wsRef.current = ws;
    ws.onopen = () => {
      if (wsRef.current !== ws) return;
      retryDelay = FIRST_RETRY_MS;
      options.onOpen(ws);
    };
    ws.onmessage = (evt) => {
      if (wsRef.current !== ws) return;
      options.onReceive?.(ws);
      readSocketMessage(evt.data, errorLabel, (message) => options.onMessage(ws, message));
    };
    ws.onclose = () => {
      options.onClosing(ws);
      if (wsRef.current !== ws) return;
      options.onLost();
      wsRef.current = null;
      if (cancelled) return;
      reconnectTimer = setTimeout(connect, retryDelay);
      retryDelay = Math.min(retryDelay * 2, MAX_RETRY_MS);
    };
    ws.onerror = () => {
      ws.close();
    };
  };

  connect();
  return () => {
    cancelled = true;
    clearTimeout(reconnectTimer);
    options.onStop?.();
    wsRef.current?.close();
  };
}

export function loadDisplayOutputs(apply: (data: unknown) => void): () => void {
  let cancelled = false;
  fetch(getApiUrl("/outputs"), { cache: "no-store" })
    .then((res) => (res.ok ? res.json() : null))
    .then((data) => {
      if (cancelled || !data) return;
      apply(data);
    })
    .catch(() => {});
  return () => {
    cancelled = true;
  };
}
