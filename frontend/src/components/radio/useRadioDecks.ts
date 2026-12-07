"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createRadioAudioEngine, type RadioAudioEngine } from "@/lib/audio/radioAudioEngine";
import { detectAutoplayAllowed } from "@/lib/player/autoplayProbe";
import { unloadMedia } from "@/lib/player/mediaElement";
import { type MixStage } from "@/lib/radio/radioMixGraph";
import { selectRadioTarget, type RadioState, type useRadioSocket } from "@/lib/radio/useRadioSocket";
import { clampMix } from "@/lib/radio/radioMix";
import { useAudioRoute } from "@/lib/outputs/useAudioRoute";
import { useDisplayOutputRedirect } from "@/lib/outputs/useDisplayOutputRedirect";
import { useMediaClockFollower } from "@/lib/playback/useMediaClockFollower";
import { useAudioContextKeepAlive } from "@/components/radio/useAudioContextKeepAlive";
import { useLevelMeter } from "@/components/radio/useLevelMeter";
import { STALL_CHECK_MS } from "@/components/radio/engine/recovery";
import { useDuckSettings } from "@/components/radio/useDuckSettings";
import { activeElement, checkStall, createDeckState, stopTimers, type DeckState } from "@/components/radio/engine/radioDecks";

export function useRadioDecks() {
  const audioARef = useRef<HTMLAudioElement | null>(null);
  const audioBRef = useRef<HTMLAudioElement | null>(null);
  const announcementAudioRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const mixStageRef = useRef<MixStage | null>(null);
  const engineRef = useRef<RadioAudioEngine | null>(null);
  const [graphReady, setGraphReady] = useState(false);
  const [unlocked, setUnlocked] = useState(false);
  const unlockedRef = useRef(false);
  const playingRef = useRef(false);
  const isPrimaryRef = useRef(false);
  const duckSettingsRef = useDuckSettings();

  const ensureEngine = useCallback((): RadioAudioEngine => {
    if (!engineRef.current) {
      engineRef.current = createRadioAudioEngine({
        getSlot: (slot) => (slot === 0 ? audioARef.current : audioBRef.current),
        getAnnouncement: () => announcementAudioRef.current,
        onGraphReady: (ctx, stage) => {
          audioCtxRef.current = ctx;
          mixStageRef.current = stage;
          setGraphReady(true);
        },
      });
    }
    return engineRef.current;
  }, []);

  const decksRef = useRef<DeckState | null>(null);
  const getDecks = useCallback((): DeckState => {
    if (!decksRef.current) {
      decksRef.current = createDeckState({
        slots: [audioARef, audioBRef],
        announcement: announcementAudioRef,
        engine: ensureEngine,
        duck: duckSettingsRef,
        unlocked: unlockedRef,
        playing: playingRef,
        isPrimary: isPrimaryRef,
      });
    }
    return decksRef.current;
  }, [ensureEngine, duckSettingsRef]);

  useEffect(() => {
    const slotA = audioARef;
    const slotB = audioBRef;
    const announcement = announcementAudioRef;
    return () => {
      stopTimers(getDecks());
      unloadMedia(slotA.current);
      unloadMedia(slotB.current);
      unloadMedia(announcement.current);
      engineRef.current?.dispose();
      engineRef.current = null;
      audioCtxRef.current = null;
      mixStageRef.current = null;
    };
  }, [getDecks]);

  return {
    getDecks, audioARef, audioBRef, announcementAudioRef, audioCtxRef, mixStageRef, graphReady, unlocked, setUnlocked,
    unlockedRef, playingRef, isPrimaryRef, ensureEngine,
  };
}

export function useRadioUnlock(radio: ReturnType<typeof useRadioDecks>, state: RadioState) {
  const { getDecks, announcementAudioRef, setUnlocked, unlockedRef, ensureEngine } = radio;
  const handleUnlock = () => {
    setUnlocked(true);
    unlockedRef.current = true;
    ensureEngine().unlock(getDecks().activeSlot, state.volume / 100);
    const radioIsActive = !!state.current_track && state.state !== "idle";
    const el = activeElement(getDecks());
    if (el && radioIsActive && state.playing) {
      el.play().catch(() => {});
    }
    const announcementAudio = announcementAudioRef.current;
    if (announcementAudio && radioIsActive && state.current_announcement) {
      announcementAudio.play().catch(() => {});
    }
  };

  const [autoplayProbed, setAutoplayProbed] = useState(false);
  const handleUnlockRef = useRef<() => void>(() => {});
  useEffect(() => {
    handleUnlockRef.current = handleUnlock;
  });
  useEffect(() => {
    let cancelled = false;
    detectAutoplayAllowed().then((allowed) => {
      if (cancelled) return;
      if (allowed && !unlockedRef.current) handleUnlockRef.current();
      setAutoplayProbed(true);
    });
    return () => {
      cancelled = true;
    };
  }, [unlockedRef]);

  return { handleUnlock, autoplayProbed };
}

export function useRadioPipeline(radio: ReturnType<typeof useRadioDecks>, socket: ReturnType<typeof useRadioSocket>) {
  const { getDecks, audioCtxRef, mixStageRef, graphReady, unlocked, unlockedRef, playingRef, isPrimaryRef, ensureEngine } = radio;
  const { state, connected, sendCommand, isPrimary, isMirror, serverNow, displayOutputs } = socket;
  const policyKey = JSON.stringify([state.sound, state.mix, state.route ?? null, Boolean(state.meter)]);
  useEffect(() => {
    const [sound, mix, route, meter] = JSON.parse(policyKey) as [
      RadioState["sound"],
      RadioState["mix"],
      RadioState["route"],
      boolean,
    ];
    ensureEngine().updatePolicy(sound, clampMix(mix), route, meter);
  }, [policyKey, ensureEngine]);
  useAudioRoute({ ctxRef: audioCtxRef, stageRef: mixStageRef, route: state.route ?? null, ready: graphReady, connected, sendCommand });
  useLevelMeter(mixStageRef, graphReady, Boolean(state.meter), isPrimary, sendCommand);
  useDisplayOutputRedirect("radio", displayOutputs);
  const activeMediaRef = useMemo(() => ({ get current() { return activeElement(getDecks()); } }), [getDecks]);
  useMediaClockFollower({
    mediaRef: activeMediaRef,
    state,
    select: selectRadioTarget,
    enabled: isMirror,
    serverNow,
    tryPlay: (el) => {
      if (unlockedRef.current) el?.play().catch(() => {});
    },
  });
  useEffect(() => {
    isPrimaryRef.current = isPrimary;
  }, [isPrimary, isPrimaryRef]);
  useEffect(() => {
    unlockedRef.current = unlocked;
  }, [unlocked, unlockedRef]);
  useEffect(() => {
    playingRef.current = state.playing;
  }, [state.playing, playingRef]);
  useEffect(() => {
    const id = setInterval(() => checkStall(getDecks(), sendCommand), STALL_CHECK_MS);
    return () => clearInterval(id);
  }, [getDecks, sendCommand]);
  useAudioContextKeepAlive(audioCtxRef, unlockedRef);
}
