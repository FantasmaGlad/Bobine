"use client";

import { useCallback, useEffect, useSyncExternalStore, type SetStateAction } from "react";

import { createApiStore, HttpStatusError, type Snapshot } from "./apiStore.ts";
import { getApiUrl } from "./apiUrl.ts";
import type { Flight } from "./singleFlight.ts";
import { subscribeServerEvents } from "../server/serverBus.ts";

async function loadJson(path: string): Promise<unknown> {
  const res = await fetch(getApiUrl(path), { cache: "no-store" });
  if (!res.ok) throw new HttpStatusError(res.status);
  return res.json();
}

export const apiStore = createApiStore(loadJson);

const NONE: Snapshot<never> = { data: undefined, failure: null };
export const NO_EVENTS: readonly string[] = [];
const noop = () => {};

function useRevalidation(path: string | null, events: readonly string[], flight?: Flight) {
  const reload = useCallback(() => {
    if (!path) return Promise.resolve();
    return flight ? flight(() => apiStore.revalidate(path)) : apiStore.revalidate(path);
  }, [path, flight]);
  useEffect(() => {
    void reload();
    const onVisible = () => {
      if (document.visibilityState === "visible") void reload();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [reload]);
  const eventKey = events.join(",");
  useEffect(() => {
    if (!path || !eventKey) return;
    const names = new Set(eventKey.split(","));
    return subscribeServerEvents((message) => {
      if (typeof message.event === "string" && names.has(message.event)) void reload();
    });
  }, [path, eventKey, reload]);
  return reload;
}

export function useApiResource<T>(path: string | null, events: readonly string[] = NO_EVENTS, flight?: Flight) {
  const subscribe = useCallback((listener: () => void) => (path ? apiStore.subscribe(path, listener) : noop), [path]);
  const snapshot = useSyncExternalStore(subscribe, () => (path ? apiStore.read<T>(path) : NONE), () => NONE);
  const reload = useRevalidation(path, events, flight);
  const set = useCallback((value: SetStateAction<T | undefined>) => {
    if (path) apiStore.update<T | undefined>(path, (current) => (typeof value === "function" ? (value as (previous: T | undefined) => T | undefined)(current) : value));
  }, [path]);
  return { data: snapshot.data, loaded: snapshot.data !== undefined, failure: snapshot.failure, reload, set };
}

const EMPTY_LIST: never[] = [];

export function useApiList<T>(path: string | null, events: readonly string[] = NO_EVENTS, flight?: Flight) {
  const { data, loaded, failure, reload, set } = useApiResource<T[]>(path, events, flight);
  const setList = useCallback((value: SetStateAction<T[]>) => {
    set((current) => (typeof value === "function" ? value(current ?? EMPTY_LIST) : value));
  }, [set]);
  return { items: Array.isArray(data) ? data : EMPTY_LIST as T[], loaded, failure, reload, setItems: setList };
}
