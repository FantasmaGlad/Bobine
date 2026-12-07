import type { Dispatch, SetStateAction } from "react";
import { createPageClientId, lockedOutput, type DisplayOutput, type DisplayOutputs, type LockedOutput } from "@/lib/outputs/displayChannel";
import { DEFAULT_OUTPUT, type OutputId } from "@/lib/outputs/outputs";
import type { ServerClockSync } from "@/lib/server/serverClockSync";
import { getApiUrl, getPlaybackWsUrl } from "@/lib/api/apiUrl";
import { flushPending, handleControlMessage, openLink, type PendingCommand } from "@/lib/playback/playbackLink";
import type { CinemaCommandAction, CinemaCommandExtra, CinemaRemoteState, PlaybackEvent, PlaybackState } from "@/lib/playback/usePlaybackSocket";

const LOCKED_NOTICE_MS = 5000;
const STALE_ACTIVE_MS = 5000;
const STALE_IDLE_MS = 35000;
const STALE_CHECK_MS = 2000;

type Ref<T> = { current: T };

export type CinemaCommandHandler = (action: CinemaCommandAction, positionSeconds: number, videoId?: number, extra?: CinemaCommandExtra) => void;

export interface PlaybackLink {
  channel: OutputId;
  role?: "kiosk";
  page?: string;
  wsRef: Ref<WebSocket | null>;
  pendingCommandsRef: Ref<PendingCommand[]>;
  bootIdRef: Ref<string | null>;
  lastMessageAtRef: Ref<number>;
  lastTickSeqRef: Ref<number | null>;
  openedRef: Ref<boolean>;
  stateRef: Ref<PlaybackState>;
  doResyncRef: Ref<() => void>;
  onEventRef: Ref<((evt: PlaybackEvent) => void) | undefined>;
  onCinemaCommandRef: Ref<CinemaCommandHandler | undefined>;
  cinemaLockedTimerRef: Ref<ReturnType<typeof setTimeout> | null>;
  clockSync: ServerClockSync;
  setState: (state: PlaybackState) => void;
  setConnected: (connected: boolean) => void;
  setIsPrimary: (primary: boolean) => void;
  setIsMirror: (mirror: boolean) => void;
  setDisplayOutputs: Dispatch<SetStateAction<DisplayOutputs>>;
  setLibraryVersion: Dispatch<SetStateAction<number>>;
  setCinemaState: (state: CinemaRemoteState | null) => void;
  setCinemaLocked: (locked: boolean) => void;
  setLockedReason: (reason: LockedOutput | null) => void;
}

let pageClientId: string | null = null;

function getPageKioskClientId(): string {
  if (typeof window === "undefined") return "";
  if (pageClientId === null) pageClientId = createPageClientId();
  return pageClientId;
}

function identify(link: PlaybackLink, ws: WebSocket): void {
  if (link.wsRef.current !== ws || ws.readyState !== WebSocket.OPEN) return;
  ws.send(JSON.stringify({
    command: "identify",
    params: { role: "kiosk", channel: link.channel, client_id: getPageKioskClientId(), ...(link.page ? { page: link.page } : {}) },
  }));
}

function onOpen(link: PlaybackLink, ws: WebSocket): void {
  const { channel, role, page } = link;
  link.setConnected(true);
  if (link.openedRef.current) link.setLibraryVersion((v) => v + 1);
  link.openedRef.current = true;
  link.lastMessageAtRef.current = Date.now();
  link.lastTickSeqRef.current = null;
  link.clockSync.start(ws, () => link.wsRef.current === ws);
  ws.send(JSON.stringify({ command: "subscribe", params: { channels: [channel] } }));
  if (role === "kiosk") {
    identify(link, ws);
  } else if (page) {
    ws.send(JSON.stringify({ command: "identify", params: { role: "viewer", channel, page } }));
  }
  flushPending(ws, link.pendingCommandsRef);
}

function showLocked(link: PlaybackLink, reason: unknown): void {
  const locked = lockedOutput(reason);
  if (!locked) return;
  link.setLockedReason(locked);
  link.setCinemaLocked(true);
  if (link.cinemaLockedTimerRef.current) clearTimeout(link.cinemaLockedTimerRef.current);
  link.cinemaLockedTimerRef.current = setTimeout(() => link.setCinemaLocked(false), LOCKED_NOTICE_MS);
}

function applyPlayback(link: PlaybackLink, parsed: Record<string, unknown>): void {
  if (parsed.cause === "position_tick" && typeof parsed.tick_seq === "number") {
    const previous = link.lastTickSeqRef.current;
    if (previous !== null && parsed.tick_seq > previous + 1) link.doResyncRef.current();
    link.lastTickSeqRef.current = parsed.tick_seq;
  }
  link.setState(parsed.data as PlaybackState);
  link.onEventRef.current?.(parsed as unknown as PlaybackEvent);
}

function onPlaybackMessage(link: PlaybackLink, parsed: Record<string, unknown>): void {
  const forThisOutput = (parsed.channel ?? DEFAULT_OUTPUT) === link.channel;
  switch (parsed.event) {
    case "command_rejected":
      showLocked(link, parsed.code);
      return;
    case "cinema_state":
      if (forThisOutput) link.setCinemaState((parsed.data as CinemaRemoteState | undefined) ?? null);
      return;
    case "cinema_command":
      if (!forThisOutput) return;
      link.onCinemaCommandRef.current?.(
        parsed.action as CinemaCommandAction,
        (parsed.position_seconds as number | undefined) ?? 0,
        (parsed.video_id as number | undefined) ?? undefined,
        { title: parsed.title, duration_seconds: parsed.duration_seconds, clock: parsed.clock, clock_video_id: parsed.clock_video_id } as CinemaCommandExtra,
      );
      return;
    case "library_change":
      link.setLibraryVersion((v) => v + 1);
      return;
    case "state_change":
    case "position_tick":
      if (forThisOutput) applyPlayback(link, parsed);
      return;
  }
}

function watchStaleLink(link: PlaybackLink): ReturnType<typeof setInterval> {
  return setInterval(() => {
    if (typeof document !== "undefined" && document.visibilityState !== "visible") return;
    const current = link.wsRef.current;
    if (!current || current.readyState !== WebSocket.OPEN) return;
    const playing = link.stateRef.current.state === "playing" || link.stateRef.current.audio_playing;
    if (Date.now() - link.lastMessageAtRef.current > (playing ? STALE_ACTIVE_MS : STALE_IDLE_MS)) current.close();
  }, STALE_CHECK_MS);
}

export function connectPlayback(link: PlaybackLink): () => void {
  const setRole = (primary: boolean) => {
    link.setIsPrimary(primary);
    link.setIsMirror(!primary);
  };
  const onVisible = () => {
    if (typeof document === "undefined" || document.visibilityState !== "visible") return;
    const ws = link.wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ command: "pong" }));
    link.doResyncRef.current();
  };
  const stop = openLink({
    url: getPlaybackWsUrl([link.channel]),
    wsRef: link.wsRef,
    errorLabel: "Message WebSocket playback invalide",
    onOpen: (ws) => onOpen(link, ws),
    onReceive: () => {
      link.lastMessageAtRef.current = Date.now();
    },
    onMessage: (ws, parsed) => {
      const control = {
        ws,
        clockSync: link.clockSync,
        bootId: link.bootIdRef,
        setRole,
        onPromoted: () => identify(link, ws),
        setDisplayOutput: (screen: OutputId, output: DisplayOutput) => link.setDisplayOutputs((prev) => ({ ...prev, [screen]: output })),
      };
      if (!handleControlMessage(parsed, control)) onPlaybackMessage(link, parsed);
    },
    onClosing: () => link.clockSync.stop(),
    onLost: () => {
      link.setConnected(false);
      link.setIsPrimary(false);
      link.setIsMirror(false);
    },
    onStop: () => {
      clearInterval(staleWatchdog);
      if (link.cinemaLockedTimerRef.current) clearTimeout(link.cinemaLockedTimerRef.current);
      if (typeof document !== "undefined") document.removeEventListener("visibilitychange", onVisible);
    },
  });
  if (typeof document !== "undefined") document.addEventListener("visibilitychange", onVisible);
  const staleWatchdog = watchStaleLink(link);
  return stop;
}

interface ResyncRefs {
  stateRef: Ref<PlaybackState>;
  onEventRef: Ref<((evt: PlaybackEvent) => void) | undefined>;
  doResyncRef: Ref<() => void>;
}

export function bindPlaybackResync(channel: OutputId, refs: ResyncRefs, setState: (state: PlaybackState) => void): () => void {
  let cancelled = false;
  refs.doResyncRef.current = () => {
    if (cancelled) return;
    fetch(getApiUrl(`/outputs/${channel}`), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((output: { playback: PlaybackState } | null) => {
        const data = output?.playback ?? null;
        if (cancelled || !data) return;
        if (JSON.stringify(refs.stateRef.current) === JSON.stringify(data)) return;
        setState(data);
        refs.onEventRef.current?.({ event: "state_change", cause: "sync", data });
      })
      .catch((err) => console.warn("Relecture de l'état de lecture impossible", err));
  };
  return () => {
    cancelled = true;
    refs.doResyncRef.current = () => {};
  };
}
