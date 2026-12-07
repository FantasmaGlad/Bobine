"use client";

import { useEffect, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { RADIO_CHANNELS, type RadioChannelId } from "@/lib/outputs/outputs";
import { getPlaybackWsUrl } from "../api/apiUrl.ts";
import { readSocketMessage } from "../server/socketMessage.ts";
import { decayLevels, feedChannel, type LevelStamps, type RadioFeed } from "./radioFeedState.ts";

const METER_RENEW_MS = 5000;
const DECAY_TICK_MS = 150;

interface FeedSinks {
  setChannels: Dispatch<SetStateAction<RadioFeed["channels"]>>;
  setLevels: Dispatch<SetStateAction<RadioFeed["levels"]>>;
  stamps: LevelStamps;
}

function requestMeters(ws: WebSocket): void {
  for (const channel of RADIO_CHANNELS) ws.send(JSON.stringify({ command: "radio_meter", params: { channel } }));
}

function onFeedMessage(ws: WebSocket, message: Record<string, unknown>, { setChannels, setLevels, stamps }: FeedSinks): void {
  const channel = message.channel as RadioChannelId;
  if (message.event === "ping") {
    ws.send(JSON.stringify({ command: "pong" }));
  } else if (message.event === "state_change" && RADIO_CHANNELS.includes(channel)) {
    setChannels((current) => ({ ...current, [channel]: feedChannel(message.data as Parameters<typeof feedChannel>[0]) }));
  } else if (message.event === "radio_levels" && RADIO_CHANNELS.includes(channel)) {
    stamps[channel] = Date.now();
    setLevels((current) => ({ ...current, [channel]: { ...current[channel], ...(message.levels as object) } }));
  }
}

function connectFeed(
  sinks: FeedSinks,
  socketRef: { current: WebSocket | null },
  meteringRef: { current: boolean },
  setConnected: (connected: boolean) => void,
): () => void {
  let cancelled = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let renew: ReturnType<typeof setInterval> | undefined;
  let delay = 1000;

  const renewMeters = (ws: WebSocket) => {
    if (meteringRef.current && ws.readyState === WebSocket.OPEN) requestMeters(ws);
  };

  const connect = () => {
    if (cancelled) return;
    const ws = new WebSocket(getPlaybackWsUrl(RADIO_CHANNELS));
    socketRef.current = ws;
    ws.onopen = () => {
      delay = 1000;
      setConnected(true);
      ws.send(JSON.stringify({ command: "subscribe", params: { channels: RADIO_CHANNELS } }));
      renewMeters(ws);
      renew = setInterval(() => renewMeters(ws), METER_RENEW_MS);
    };
    ws.onmessage = (event) => readSocketMessage(event.data, "Message WebSocket du flux radio invalide", (message) => onFeedMessage(ws, message, sinks));
    ws.onclose = () => {
      if (renew) clearInterval(renew);
      setConnected(false);
      if (socketRef.current === ws) socketRef.current = null;
      if (cancelled) return;
      timer = setTimeout(connect, delay);
      delay = Math.min(delay * 2, 30000);
    };
    ws.onerror = () => ws.close();
  };
  connect();
  return () => {
    cancelled = true;
    if (timer) clearTimeout(timer);
    if (renew) clearInterval(renew);
    socketRef.current?.close();
    socketRef.current = null;
  };
}

export function useRadioFeed(enabled: boolean, metering: boolean): RadioFeed {
  const [connected, setConnected] = useState(false);
  const [channels, setChannels] = useState<RadioFeed["channels"]>({});
  const [levels, setLevels] = useState<RadioFeed["levels"]>({});
  const stampsRef = useRef<LevelStamps>({});
  const meteringRef = useRef(metering);
  const socketRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    meteringRef.current = metering;
    const ws = socketRef.current;
    if (metering && ws && ws.readyState === WebSocket.OPEN) requestMeters(ws);
  }, [metering]);

  useEffect(() => {
    if (!enabled) return;
    return connectFeed({ setChannels, setLevels, stamps: stampsRef.current }, socketRef, meteringRef, setConnected);
  }, [enabled]);

  useEffect(() => {
    if (!enabled || !metering) return;
    const id = setInterval(() => {
      const now = Date.now();
      setLevels((current) => decayLevels(current, stampsRef.current, now));
    }, DECAY_TICK_MS);
    return () => clearInterval(id);
  }, [enabled, metering]);

  return { connected, channels, levels };
}
