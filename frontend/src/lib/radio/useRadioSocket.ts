"use client";

import { useCallback, useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import type { ClockAnchor } from "@/lib/playback/playbackClock";
import { ServerClockSync } from "@/lib/server/serverClockSync";
import { parseDisplayOutputs, type DisplayOutput, type DisplayOutputs } from "@/lib/outputs/displayChannel";
import { DEFAULT_RADIO_CHANNEL, outputOfRadio, type OutputId, type RadioChannelId } from "@/lib/outputs/outputs";
import { defaultSound, type RadioSoundSettings } from "@/lib/radio/radioSound";
import { defaultMix, type RadioMix } from "@/lib/radio/radioMix";
import type { RadioRoute } from "@/lib/outputs/audioRoute";
import type { ClockTarget } from "@/lib/playback/mediaClockFollower";
import { getApiUrl, getPlaybackWsUrl } from "@/lib/api/apiUrl";
import { flushPending, handleControlMessage, loadDisplayOutputs, openLink, sendOrQueue, type PendingCommand } from "@/lib/playback/playbackLink";
import type { RadioCommand } from "@/lib/playback/playbackCommands.generated";

export interface RadioTrackInfo {
  id: number;
  title: string;
  artist: string | null;
  album: string | null;
  genre?: string | null;
  duration_seconds: number | null;
  cover_url: string | null;
}

export type RadioRepeatMode = "off" | "playlist" | "track";

export interface RadioAnnouncementInfo {
  id: number;
  description: string;
  mode: "wait_end" | "duck";
}

export interface RadioState {
  state: "idle" | "playing" | "paused" | "announcing";
  playlist_id: number | null;
  playlist_name: string | null;
  index: number | null;
  current_track: RadioTrackInfo | null;
  next_track: RadioTrackInfo | null;
  queue_length: number;
  queue_revision: number;
  upcoming_seconds: number;
  position_seconds: number;
  duration_seconds: number | null;
  clock?: ClockAnchor | null;
  volume: number;
  shuffle: boolean;
  repeat: RadioRepeatMode;
  playing: boolean;
  crossfade_seconds: number;
  current_announcement: RadioAnnouncementInfo | null;
  tracks_since_announcement: number;
  sound: RadioSoundSettings;
  mix: RadioMix;
  route: RadioRoute | null;
  meter: boolean;
}

const SILENT_LINK_MS = 75_000;

const DEFAULT_STATE: RadioState = {
  state: "idle",
  playlist_id: null,
  playlist_name: null,
  index: null,
  current_track: null,
  next_track: null,
  queue_length: 0,
  queue_revision: 0,
  upcoming_seconds: 0,
  position_seconds: 0,
  duration_seconds: null,
  volume: 100,
  shuffle: false,
  repeat: "off",
  playing: false,
  crossfade_seconds: 4,
  current_announcement: null,
  tracks_since_announcement: 0,
  sound: defaultSound(),
  mix: defaultMix(),
  route: null,
  meter: false,
  clock: null,
};

export function selectRadioTarget(state: RadioState): ClockTarget {
  if (!state.current_track || (state.state !== "playing" && state.state !== "paused")) {
    return { anchor: null, mode: null };
  }
  return { anchor: state.clock, mode: state.playing ? "playing" : "paused", key: state.current_track.id };
}

export interface RadioEvent {
  event: "state_change";
  cause: string;
  channel: RadioChannelId;
  data: RadioState;
  client_ts?: number;
}

interface RadioLink {
  channel: RadioChannelId;
  role?: "kiosk";
  wsRef: { current: WebSocket | null };
  pendingCommandsRef: { current: PendingCommand[] };
  bootIdRef: { current: string | null };
  clockSync: ServerClockSync;
  setConnected: (connected: boolean) => void;
  setIsPrimary: (primary: boolean) => void;
  setIsMirror: (mirror: boolean) => void;
  setDisplayOutputs: Dispatch<SetStateAction<DisplayOutputs>>;
  applyState: (data: RadioState, evt: Omit<RadioEvent, "data">) => void;
}

function connectRadio(link: RadioLink): () => void {
  const { channel, role, wsRef, clockSync, setConnected, setIsPrimary, setIsMirror } = link;
  let silenceTimer: ReturnType<typeof setTimeout> | undefined;
  const setRole = (primary: boolean) => {
    setIsPrimary(primary);
    setIsMirror(!primary);
  };
  return openLink({
    url: getPlaybackWsUrl([channel]),
    wsRef,
    errorLabel: "Message WebSocket radio invalide",
    onOpen: (ws) => {
      setConnected(true);
      ws.send(JSON.stringify({ command: "subscribe", params: { channels: [channel] } }));
      clockSync.start(ws, () => wsRef.current === ws);
      if (role === "kiosk") ws.send(JSON.stringify({ command: "identify", params: { role: "kiosk", channel } }));
      flushPending(ws, link.pendingCommandsRef);
    },
    onReceive: (ws) => {
      clearTimeout(silenceTimer);
      silenceTimer = setTimeout(() => ws.close(), SILENT_LINK_MS);
    },
    onMessage: (ws, parsed) => {
      const control = {
        ws,
        clockSync,
        bootId: link.bootIdRef,
        setRole,
        onPromoted: () => setRole(true),
        setDisplayOutput: (screen: OutputId, output: DisplayOutput) => link.setDisplayOutputs((prev) => ({ ...prev, [screen]: output })),
      };
      if (handleControlMessage(parsed, control)) return;
      if (parsed.event === "state_change" && parsed.channel === channel) link.applyState(parsed.data as RadioState, parsed as unknown as RadioEvent);
    },
    onClosing: () => {
      clearTimeout(silenceTimer);
      clockSync.stop();
    },
    onLost: () => {
      setConnected(false);
      setIsPrimary(false);
      setIsMirror(false);
    },
    onStop: () => clearTimeout(silenceTimer),
  });
}

export function useRadioSocket(
  onEvent?: (evt: RadioEvent) => void,
  role?: "kiosk",
  channel: RadioChannelId = DEFAULT_RADIO_CHANNEL,
) {
  const [state, setState] = useState<RadioState>(DEFAULT_STATE);
  const [connected, setConnected] = useState(false);
  const [isPrimary, setIsPrimary] = useState(false);
  const [isMirror, setIsMirror] = useState(false);
  const [displayOutputs, setDisplayOutputs] = useState<DisplayOutputs>({});
  const wsRef = useRef<WebSocket | null>(null);
  const pendingCommandsRef = useRef<PendingCommand[]>([]);
  const onEventRef = useRef(onEvent);
  const bootIdRef = useRef<string | null>(null);
  const clockSyncRef = useRef(new ServerClockSync());

  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  const applyState = useCallback((data: RadioState, evt: Omit<RadioEvent, "data">) => {
    setState(data);
    onEventRef.current?.({ ...evt, data });
  }, []);

  useEffect(() => connectRadio({
    channel, role, wsRef, pendingCommandsRef, bootIdRef, clockSync: clockSyncRef.current,
    setConnected, setIsPrimary, setIsMirror, setDisplayOutputs, applyState,
  }), [role, channel, applyState]);

  useEffect(() => {
    let cancelled = false;
    const resync = () => {
      if (document.visibilityState !== "visible") return;
      fetch(getApiUrl(`/outputs/${outputOfRadio(channel).id}`), { cache: "no-store" })
        .then((res) => (res.ok ? res.json() : null))
        .then((output: { radio: RadioState } | null) => {
          if (!cancelled && output?.radio) applyState(output.radio, { event: "state_change", cause: "sync", channel });
        })
        .catch((err) => console.warn("Relecture de l'état radio impossible", err));
    };
    document.addEventListener("visibilitychange", resync);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", resync);
    };
  }, [channel, applyState]);

  useEffect(() => loadDisplayOutputs((data) => setDisplayOutputs((prev) => parseDisplayOutputs(data, prev))), []);

  const sendCommand = useCallback((command: RadioCommand, params: Record<string, unknown> = {}) => {
    sendOrQueue(wsRef.current, pendingCommandsRef, command, channel, params);
  }, [channel]);

  const serverNow = useCallback(() => clockSyncRef.current.serverNow(), []);

  return { state, connected, sendCommand, isPrimary, isMirror, serverNow, displayOutputs };
}
