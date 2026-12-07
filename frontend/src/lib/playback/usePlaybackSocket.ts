"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { parseDisplayOutputs, type DisplayOutputs, type LockedOutput } from "@/lib/outputs/displayChannel";
import { DEFAULT_OUTPUT, type OutputId } from "@/lib/outputs/outputs";
import { type ClockAnchor } from "@/lib/playback/playbackClock";
import type { RadioSoundSettings } from "@/lib/radio/radioSound";
import { ServerClockSync } from "@/lib/server/serverClockSync";
import { loadDisplayOutputs, sendOrQueue, type PendingCommand } from "@/lib/playback/playbackLink";
import { bindPlaybackResync, connectPlayback, type CinemaCommandHandler } from "@/lib/playback/playbackConnection";
import type { PlaybackCommand } from "@/lib/playback/playbackCommands.generated";

export type PlaybackStateValue =
  | "waiting"
  | "playing"
  | "paused"
  | "coach_mode"
  | "offline"
  | "playlist_waiting"
  | "background";

export interface PlaybackVideo {
  id: number;
  title: string;
  duration_seconds: number | null;
  program?: string | null;
  release?: string | null;
  thumbnail_url?: string | null;
  thumbnail_path?: string | null;
  description?: string | null;
  audio_channels?: number | null;
  audio_codec?: string | null;
  fps?: number | null;
  bitrate_kbps?: number | null;
  width?: number | null;
  height?: number | null;
}

export interface PlaybackBackground {
  id: number;
  title: string;
  is_image?: boolean;
}

export type AudioChainMode = "auto" | "timer" | "manual";

export interface PlaybackAudioCourse {
  id: number;
  title: string;
  program: string | null;
  background_id: number | null;
}

export interface PlaybackAudioTrack {
  id: number;
  number: number | null;
  title: string;
  duration_seconds: number | null;
  background_id?: number | null;
  background_title?: string | null;
  background_is_image?: boolean;
}

export interface PlaybackState {
  state: PlaybackStateValue;
  current_video: PlaybackVideo | null;
  subtitle?: number | "off" | null;
  position_seconds: number;
  volume: number;
  sound?: RadioSoundSettings;
  speed: number;
  playlist_id: number | null;
  playlist_name: string | null;
  playlist_items: PlaybackVideo[] | null;
  playlist_index: number | null;
  playlist_waiting_remaining: number | null;
  current_background: PlaybackBackground | null;
  current_audio_course: PlaybackAudioCourse | null;
  audio_tracks: PlaybackAudioTrack[] | null;
  audio_track_index: number | null;
  audio_playing: boolean;
  audio_position_seconds: number;
  audio_chain_mode: AudioChainMode;
  audio_chain_timer_seconds: number;
  audio_chain_wait_remaining: number | null;
  clock?: ClockAnchor | null;
  audio_clock?: ClockAnchor | null;
}


export interface CinemaRemoteState {
  title: string | null;
  program: string | null;
  position_seconds: number;
  duration_seconds: number;
  playing: boolean;
  video_id?: number | null;
  reported_at: number;
}

export interface CinemaCommandExtra {
  title?: string;
  duration_seconds?: number | null;
  clock?: ClockAnchor;
  clock_video_id?: number;
}

export type CinemaCommandAction = "play" | "pause" | "seek" | "stop" | "launch";

export interface PlaybackEvent {
  event: "state_change" | "position_tick";
  cause: string;
  client_ts?: number;
  channel?: OutputId;
  data: PlaybackState;
  tick_seq?: number;
}

const DEFAULT_STATE: PlaybackState = {
  state: "waiting",
  current_video: null,
  position_seconds: 0,
  volume: 100,
  speed: 1.0,
  playlist_id: null,
  playlist_name: null,
  playlist_items: null,
  playlist_index: null,
  playlist_waiting_remaining: null,
  current_background: null,
  current_audio_course: null,
  audio_tracks: null,
  audio_track_index: null,
  audio_playing: false,
  audio_position_seconds: 0,
  audio_chain_mode: "auto",
  audio_chain_timer_seconds: 20,
  audio_chain_wait_remaining: null,
  clock: null,
  audio_clock: null,
};

export function usePlaybackSocket(
  onEvent?: (evt: PlaybackEvent) => void,
  role?: "kiosk",
  channel: OutputId = DEFAULT_OUTPUT,
  onCinemaCommand?: CinemaCommandHandler,
  page?: string,
) {
  const [state, setState] = useState<PlaybackState>(DEFAULT_STATE);
  const [connected, setConnected] = useState(false);
  const [cinemaState, setCinemaState] = useState<CinemaRemoteState | null>(null);
  const [displayOutputs, setDisplayOutputs] = useState<DisplayOutputs>({});
  const [cinemaLocked, setCinemaLocked] = useState(false);
  const [lockedReason, setLockedReason] = useState<LockedOutput | null>(null);
  const cinemaLockedTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [isPrimary, setIsPrimary] = useState(false);
  const [isMirror, setIsMirror] = useState(false);
  const [libraryVersion, setLibraryVersion] = useState(0);
  const wsRef = useRef<WebSocket | null>(null);
  const lastMessageAtRef = useRef(0);
  const pendingCommandsRef = useRef<PendingCommand[]>([]);
  const bootIdRef = useRef<string | null>(null);
  const lastTickSeqRef = useRef<number | null>(null);
  const clockSyncRef = useRef(new ServerClockSync());
  const doResyncRef = useRef<() => void>(() => {});
  const openedRef = useRef(false);
  const onEventRef = useRef(onEvent);
  const onCinemaCommandRef = useRef(onCinemaCommand);
  const stateRef = useRef<PlaybackState>(DEFAULT_STATE);

  useEffect(() => {
    onEventRef.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    onCinemaCommandRef.current = onCinemaCommand;
  }, [onCinemaCommand]);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  useEffect(() => connectPlayback({
    channel, role, page, wsRef, pendingCommandsRef, bootIdRef, lastMessageAtRef, lastTickSeqRef, openedRef, stateRef,
    doResyncRef, onEventRef, onCinemaCommandRef, cinemaLockedTimerRef, clockSync: clockSyncRef.current,
    setState, setConnected, setIsPrimary, setIsMirror, setDisplayOutputs, setLibraryVersion, setCinemaState, setCinemaLocked, setLockedReason,
  }), [role, channel, page]);

  useEffect(() => bindPlaybackResync(channel, { stateRef, onEventRef, doResyncRef }, setState), [channel]);

  useEffect(() => loadDisplayOutputs((data) => setDisplayOutputs((prev) => parseDisplayOutputs(data, prev))), []);

  const serverNow = useCallback(() => clockSyncRef.current.serverNow(), []);

  const sendCommand = useCallback((command: PlaybackCommand, params: Record<string, unknown> = {}) => {
    sendOrQueue(wsRef.current, pendingCommandsRef, command, channel, params);
  }, [channel]);

  return {
    state, connected, sendCommand, serverNow, isPrimary, isMirror, displayOutputs,
    cinemaLocked, lockedReason, cinemaState, libraryVersion,
  };
}

