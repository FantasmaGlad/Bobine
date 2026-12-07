"use client";

import { useEffect, useRef } from "react";
import { subscribeServerEvents, type ServerMessage } from "./serverBus.ts";

export type { ServerMessage };

export function useServerEvent(event: string, onMessage: (message: ServerMessage) => void, enabled = true): void {
  const callbackRef = useRef(onMessage);
  useEffect(() => {
    callbackRef.current = onMessage;
  }, [onMessage]);

  useEffect(() => {
    if (!enabled) return;
    return subscribeServerEvents((message) => {
      if (message.event === event) callbackRef.current(message);
    });
  }, [event, enabled]);
}
