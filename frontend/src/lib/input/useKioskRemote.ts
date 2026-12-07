"use client";

import { useEffect, useRef } from "react";
import { currentRemoteBindings, loadRemoteBindings } from "./bindings/remoteBindingsStore.ts";
import { actionHandlers, createFire, type RemoteHandlers } from "./dispatch.ts";
import { listenGamepads } from "./gamepad.ts";
import { listenKeyboard } from "./keyboard.ts";
import { claimNativeRemote, listenNative, subscribeWindowInputs } from "./native.ts";

export function useKioskRemote(getHandlers: () => RemoteHandlers, enabled = true) {
  const handlersRef = useRef(getHandlers);
  useEffect(() => {
    handlersRef.current = getHandlers;
  });

  useEffect(() => {
    if (!enabled) return;
    void loadRemoteBindings();
    const fire = createFire(() => actionHandlers(handlersRef.current()));
    const stops = [
      listenKeyboard(fire),
      listenGamepads(fire),
      listenNative(fire, currentRemoteBindings),
      listenNative(fire, currentRemoteBindings, subscribeWindowInputs),
      claimNativeRemote(),
    ];
    return () => stops.forEach((stop) => stop());
  }, [enabled]);
}
