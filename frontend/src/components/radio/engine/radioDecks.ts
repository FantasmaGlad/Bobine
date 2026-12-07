import { getApiUrl } from "@/lib/api/apiUrl";
import type { RadioAudioEngine } from "@/lib/audio/radioAudioEngine";
import { unloadMedia } from "@/lib/player/mediaElement";
import type { RadioEvent, RadioState, RadioTrackInfo } from "@/lib/radio/useRadioSocket";
import { planAnnouncement, type ActiveAnnouncement, type DuckSettings } from "./announcements";
import { crossfadeDurationMs, crossfadeSeconds, crossfadeTarget } from "./crossfade";
import { RECOVERY_POLL_MS, recoveryOutcome, stalled } from "./recovery";
import { decideTrack, otherSlot, shouldSyncSameTrackGain, targetGain, transportAction, type Slot } from "./trackSync";
import type { SendRadio } from "@/lib/playback/sendCommand";

const REPORT_INTERVAL_MS = 900;


type Ref<T> = { readonly current: T };

export interface DeckWiring {
  slots: [Ref<HTMLAudioElement | null>, Ref<HTMLAudioElement | null>];
  announcement: Ref<HTMLAudioElement | null>;
  engine: () => RadioAudioEngine;
  duck: Ref<DuckSettings>;
  unlocked: Ref<boolean>;
  playing: Ref<boolean>;
  isPrimary: Ref<boolean>;
}

export interface DeckState {
  wiring: DeckWiring;
  activeSlot: Slot;
  slotTrackId: [number | null, number | null];
  crossfading: boolean;
  lastProgress: [number, number];
  recovering: boolean;
  activeAnnouncement: ActiveAnnouncement | null;
  announcementFadeOut: ReturnType<typeof setTimeout> | null;
  recoveryPoll: ReturnType<typeof setInterval> | null;
  lastReport: number;
}

export function createDeckState(wiring: DeckWiring): DeckState {
  return {
    wiring, activeSlot: 0, slotTrackId: [null, null], crossfading: false, lastProgress: [0, 0], recovering: false,
    activeAnnouncement: null, announcementFadeOut: null, recoveryPoll: null, lastReport: 0,
  };
}

export const activeElement = (s: DeckState) => s.wiring.slots[s.activeSlot].current;
const setGainNow = (s: DeckState, slot: Slot, value: number) => s.wiring.engine().setSlotGain(slot, value);
const rampGain = (s: DeckState, slot: Slot, to: number, durationMs: number) => s.wiring.engine().rampSlotGain(slot, to, durationMs);

function loadDirect(s: DeckState, track: RadioTrackInfo, positionSeconds: number, playing: boolean, gainValue: number): void {
  const slot = s.activeSlot;
  const el = s.wiring.slots[slot].current;
  if (!el) return;
  s.slotTrackId[slot] = track.id;
  s.lastProgress[slot] = Date.now();
  el.src = getApiUrl(`/radio/tracks/${track.id}/stream`);
  el.load();
  setGainNow(s, slot, gainValue);
  const onReady = () => {
    el.removeEventListener("canplay", onReady);
    try {
      el.currentTime = positionSeconds || 0;
    } catch {
    }
    if (playing && s.wiring.unlocked.current) el.play().catch(() => {});
  };
  el.addEventListener("canplay", onReady);
}

function startCrossfade(s: DeckState, nextTrack: RadioTrackInfo, volumePercent: number, seconds: number): void {
  if (s.crossfading) return;
  const fromSlot = s.activeSlot;
  const toSlot = otherSlot(fromSlot);
  const toEl = s.wiring.slots[toSlot].current;
  if (!toEl || !s.wiring.unlocked.current) return;
  s.crossfading = true;
  s.slotTrackId[toSlot] = nextTrack.id;
  s.lastProgress[toSlot] = Date.now();
  toEl.src = getApiUrl(`/radio/tracks/${nextTrack.id}/stream`);
  toEl.currentTime = 0;
  setGainNow(s, toSlot, 0);
  toEl.play().catch(() => {});
  const durationMs = crossfadeDurationMs(seconds);
  rampGain(s, fromSlot, 0, durationMs);
  rampGain(s, toSlot, volumePercent / 100, durationMs);
}

export function abortCrossfadeIfAny(s: DeckState, restoreVolumePercent: number): void {
  if (!s.crossfading) return;
  const idle = otherSlot(s.activeSlot);
  s.wiring.slots[idle].current?.pause();
  setGainNow(s, idle, 0);
  setGainNow(s, s.activeSlot, restoreVolumePercent / 100);
  s.slotTrackId[idle] = null;
  s.crossfading = false;
}

function startAnnouncement(s: DeckState, audio: HTMLAudioElement, data: RadioState, plan: Extract<ReturnType<typeof planAnnouncement>, { kind: "start" }>): void {
  const ann = data.current_announcement;
  if (!ann) return;
  s.activeAnnouncement = { id: ann.id, mode: ann.mode };
  abortCrossfadeIfAny(s, data.volume);
  if (s.announcementFadeOut) {
    clearTimeout(s.announcementFadeOut);
    s.announcementFadeOut = null;
  }
  audio.src = getApiUrl(`/radio/announcements/${ann.id}/stream`);
  audio.load();
  if (s.wiring.unlocked.current) audio.play().catch(() => {});
  const [from, to] = plan.announcementGain;
  s.wiring.engine().rampAnnouncementGain(from, to, plan.fadeMs);
  if (plan.musicRamp !== null) rampGain(s, s.activeSlot, plan.musicRamp, plan.fadeMs);
}

function endAnnouncement(s: DeckState, audio: HTMLAudioElement, plan: Extract<ReturnType<typeof planAnnouncement>, { kind: "end" }>): void {
  s.activeAnnouncement = null;
  s.wiring.engine().rampAnnouncementGain(null, plan.announcementGain[1], plan.unloadAfterMs);
  s.announcementFadeOut = setTimeout(() => {
    unloadMedia(audio);
    s.announcementFadeOut = null;
  }, plan.unloadAfterMs);
  if (plan.musicRamp !== null) rampGain(s, s.activeSlot, plan.musicRamp, plan.unloadAfterMs);
}

function applyAnnouncement(s: DeckState, data: RadioState): void {
  const audio = s.wiring.announcement.current;
  if (!audio) return;
  const plan = planAnnouncement(s.activeAnnouncement, data.current_announcement, data.volume, s.wiring.duck.current);
  if (plan.kind === "start") startAnnouncement(s, audio, data, plan);
  else if (plan.kind === "end") endAnnouncement(s, audio, plan);
}

function syncSameTrack(s: DeckState, evt: RadioEvent, ducking: boolean): void {
  const data = evt.data;
  const slot = s.activeSlot;
  const el = s.wiring.slots[slot].current;
  if (!el) return;
  const duck = s.wiring.duck.current;
  const transport = transportAction(evt.cause, data.current_announcement, data.playing, el.paused, s.crossfading);
  if (transport.abortCrossfade) abortCrossfadeIfAny(s, ducking ? duck.level : data.volume);
  if (shouldSyncSameTrackGain(evt.cause, ducking, s.crossfading, Boolean(s.announcementFadeOut))) {
    const gain = targetGain("same", ducking, data.volume, duck);
    if (gain !== null) setGainNow(s, slot, gain);
  }
  const { seek, action } = transport;
  if (seek) {
    try {
      el.currentTime = data.position_seconds;
    } catch {
    }
  }
  if (action === "play" && s.wiring.unlocked.current) el.play().catch(() => {});
  else if (action === "pause") el.pause();
}

function promoteCrossfadeSlot(s: DeckState, playing: boolean, gain: number): void {
  const fromSlot = s.activeSlot;
  const toSlot = otherSlot(fromSlot);
  setGainNow(s, fromSlot, 0);
  setGainNow(s, toSlot, gain);
  s.wiring.slots[fromSlot].current?.pause();
  s.activeSlot = toSlot;
  s.crossfading = false;
  const newEl = s.wiring.slots[toSlot].current;
  if (newEl && !playing && !newEl.paused) newEl.pause();
}

export function applyRadioEvent(s: DeckState, evt: RadioEvent): void {
  applyAnnouncement(s, evt.data);
  const data = evt.data;
  const ducking = s.activeAnnouncement?.mode === "duck";
  const track = data.current_track;
  const decision = decideTrack(track?.id ?? null, { active: s.activeSlot, trackIds: s.slotTrackId, crossfading: s.crossfading });
  if (decision === "unload" || !track) {
    for (const slot of [0, 1] as Slot[]) {
      unloadMedia(s.wiring.slots[slot].current);
      s.slotTrackId[slot] = null;
    }
    s.crossfading = false;
    return;
  }
  if (decision === "same") return syncSameTrack(s, evt, ducking);
  const gain = targetGain(decision, ducking, data.volume, s.wiring.duck.current) ?? 0;
  if (decision === "promote") return promoteCrossfadeSlot(s, data.playing, gain);
  abortCrossfadeIfAny(s, data.volume);
  loadDirect(s, track, data.position_seconds || 0, data.playing, gain);
}

export function slotProgress(s: DeckState, slot: Slot, state: RadioState, sendCommand: SendRadio): void {
  const el = s.wiring.slots[slot].current;
  if (!el || slot !== s.activeSlot) return;
  s.lastProgress[slot] = Date.now();
  if (s.wiring.isPrimary.current) {
    const nowMs = Date.now();
    if (nowMs - s.lastReport >= REPORT_INTERVAL_MS) {
      s.lastReport = nowMs;
      sendCommand("report_position", { position_seconds: el.currentTime });
    }
  }
  const flags = { crossfading: s.crossfading, graphReady: s.wiring.unlocked.current, announcing: Boolean(s.activeAnnouncement) };
  const nextTrack = crossfadeTarget(state, el, flags);
  if (nextTrack) startCrossfade(s, nextTrack, state.volume, crossfadeSeconds(state));
}

export function slotEnded(s: DeckState, slot: Slot, sendCommand: SendRadio): void {
  if (slot === s.activeSlot) sendCommand("radio_track_ended", { track_id: s.slotTrackId[slot] });
}

export function attemptRecovery(s: DeckState, slot: Slot, sendCommand: SendRadio): void {
  if (s.recovering || slot !== s.activeSlot) return;
  s.recovering = true;
  const el = s.wiring.slots[slot].current;
  if (el) {
    const pos = el.currentTime;
    try {
      el.load();
      el.currentTime = pos;
    } catch {
    }
    if (s.wiring.unlocked.current) el.play().catch(() => {});
  }
  const attemptStartedAt = Date.now();
  s.lastProgress[slot] = attemptStartedAt;
  if (s.recoveryPoll) clearInterval(s.recoveryPoll);
  const pollId = setInterval(() => {
    const outcome = recoveryOutcome(
      s.lastProgress[slot] > attemptStartedAt,
      Date.now() - attemptStartedAt,
      slot === s.activeSlot,
      s.wiring.playing.current,
      Boolean(s.activeAnnouncement),
    );
    if (outcome === "wait") return;
    clearInterval(pollId);
    s.recovering = false;
    if (outcome === "skip") sendCommand("radio_track_ended", { track_id: s.slotTrackId[slot] });
  }, RECOVERY_POLL_MS);
  s.recoveryPoll = pollId;
}

export function slotError(s: DeckState, slot: Slot, volume: number, sendCommand: SendRadio): void {
  if (slot === s.activeSlot) {
    attemptRecovery(s, slot, sendCommand);
  } else if (s.crossfading) {
    abortCrossfadeIfAny(s, volume);
  }
}

export function checkStall(s: DeckState, sendCommand: SendRadio): void {
  const slot = s.activeSlot;
  const sinceProgress = Date.now() - s.lastProgress[slot];
  if (stalled(s.wiring.playing.current, Boolean(s.activeAnnouncement), s.recovering, sinceProgress)) attemptRecovery(s, slot, sendCommand);
}

export function stopTimers(s: DeckState): void {
  if (s.announcementFadeOut) clearTimeout(s.announcementFadeOut);
  if (s.recoveryPoll) clearInterval(s.recoveryPoll);
}
