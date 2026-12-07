import { anchorPosition, explicitSeekDue, lateStartNeedsSeek, msUntilStart, planDrift, SETTLE_AFTER_SEEK_MS, type ClockAnchor } from "./playbackClock.ts";

const HOLD_SEEK_THRESHOLD_S = 0.25;
const MIN_MS_BETWEEN_SEEKS = 4000;
const SEEK_LATENCY_COMPENSATION_S = 0.2;
const START_ARM_WINDOW_MS = 600;
const PLAY_RETRY_MS = 1000;
const RESUME_FALLBACK_MS = 1500;
const RATE_EPSILON = 0.001;

export interface ClockTarget {
  anchor: ClockAnchor | null | undefined;
  mode: "playing" | "paused" | null;
  key?: string | number | null;
}

export interface FollowerDeps {
  media: () => HTMLMediaElement | null;
  target: () => ClockTarget;
  enabled: () => boolean;
  rateCorrection: () => boolean;
  isMediaForKey: () => ((el: HTMLMediaElement, key: string | number | null | undefined) => boolean) | undefined;
  serverNow: () => number;
  tryPlay: (el: HTMLMediaElement | null | undefined) => void;
  onSeek: () => void;
}

export interface ClockFollower {
  tick: () => void;
  dispose: () => void;
}

interface FollowerState {
  deps: FollowerDeps;
  correcting: boolean;
  lastSeekAt: number;
  handledEpoch: number | undefined;
  lastPlayAttemptAt: number;
  startTimer: ReturnType<typeof setTimeout> | null;
}

const sinceSeek = (s: FollowerState) => Date.now() - s.lastSeekAt;
const shouldPlay = (s: FollowerState) => s.deps.target().mode === "playing";

function playThrottled(s: FollowerState, video: HTMLMediaElement): void {
  if (Date.now() - s.lastPlayAttemptAt < PLAY_RETRY_MS) return;
  s.lastPlayAttemptAt = Date.now();
  s.deps.tryPlay(video);
}

function resumeAfterSeek(s: FollowerState, video: HTMLMediaElement): void {
  const onSeeked = () => {
    video.removeEventListener("seeked", onSeeked);
    s.deps.tryPlay(video);
  };
  video.addEventListener("seeked", onSeeked, { once: true });
  setTimeout(() => {
    video.removeEventListener("seeked", onSeeked);
    if (video.paused && shouldPlay(s)) s.deps.tryPlay(video);
  }, RESUME_FALLBACK_MS);
}

function seekSafely(s: FollowerState, video: HTMLMediaElement, position: number, resume: boolean): void {
  s.lastSeekAt = Date.now();
  s.deps.onSeek();
  const wasPlaying = !video.paused;
  if (wasPlaying) video.pause();
  try {
    video.currentTime = Math.max(0, position);
  } catch {
    return;
  }
  if (resume && wasPlaying) resumeAfterSeek(s, video);
}

function holdPosition(s: FollowerState, video: HTMLMediaElement, target: number, nominal: number): void {
  if (!video.paused) video.pause();
  if (video.playbackRate !== nominal) video.playbackRate = nominal;
  s.correcting = false;
  if (Math.abs(video.currentTime - target) > HOLD_SEEK_THRESHOLD_S) seekSafely(s, video, target, false);
}

function awaitStart(s: FollowerState, video: HTMLMediaElement, anchor: ClockAnchor, wait: number): void {
  if (!video.paused) video.pause();
  if (Math.abs(video.currentTime - anchor.pos) > HOLD_SEEK_THRESHOLD_S) {
    seekSafely(s, video, anchor.pos, false);
    return;
  }
  if (wait > START_ARM_WINDOW_MS || s.startTimer !== null) return;
  s.startTimer = setTimeout(() => {
    s.startTimer = null;
    const v = s.deps.media();
    if (v && v.paused && shouldPlay(s)) s.deps.tryPlay(v);
  }, wait);
}

function startLate(s: FollowerState, video: HTMLMediaElement, target: number): void {
  if (lateStartNeedsSeek(video.currentTime - target, sinceSeek(s))) {
    seekSafely(s, video, target + SEEK_LATENCY_COMPENSATION_S, true);
  }
  playThrottled(s, video);
}

function applyRate(video: HTMLMediaElement, rate: number): void {
  if (Math.abs(video.playbackRate - rate) > RATE_EPSILON) video.playbackRate = rate;
}

function followDrift(s: FollowerState, video: HTMLMediaElement, anchor: ClockAnchor, target: number): void {
  if (video.readyState < HTMLMediaElement.HAVE_FUTURE_DATA) return;
  const explicit = anchor.epoch !== undefined && anchor.epoch !== s.handledEpoch;
  if (anchor.epoch !== undefined) s.handledEpoch = anchor.epoch;
  if (!explicit && sinceSeek(s) < SETTLE_AFTER_SEEK_MS) return;
  const plan = planDrift(video.currentTime - target, anchor.rate, s.correcting, explicitSeekDue(explicit, sinceSeek(s)));
  if (plan.action === "seek") {
    if (explicit || sinceSeek(s) >= MIN_MS_BETWEEN_SEEKS) {
      s.correcting = false;
      video.playbackRate = anchor.rate;
      seekSafely(s, video, target + SEEK_LATENCY_COMPENSATION_S, true);
    }
    return;
  }
  if (!s.deps.rateCorrection()) {
    s.correcting = false;
    applyRate(video, anchor.rate);
    return;
  }
  s.correcting = plan.action === "rate";
  applyRate(video, plan.playbackRate);
}

function followable(s: FollowerState, video: HTMLMediaElement | null, target: ClockTarget): video is HTMLMediaElement {
  if (!video || !video.src || !target.anchor || target.mode === null) return false;
  if (video.ended) return false;
  const isMediaForKey = s.deps.isMediaForKey();
  if (isMediaForKey && !isMediaForKey(video, target.key)) return false;
  return video.readyState >= HTMLMediaElement.HAVE_METADATA;
}

function tick(s: FollowerState): void {
  if (!s.deps.enabled()) return;
  const video = s.deps.media();
  const current = s.deps.target();
  if (!followable(s, video, current)) return;
  const anchor = current.anchor as ClockAnchor;
  const now = s.deps.serverNow();
  const target = anchorPosition(anchor, now);
  if (video.seeking) return;
  if (current.mode === "paused" || !anchor.running) {
    holdPosition(s, video, target, anchor.rate);
    return;
  }
  const wait = msUntilStart(anchor, now);
  if (wait > 0) awaitStart(s, video, anchor, wait);
  else if (video.paused) startLate(s, video, target);
  else followDrift(s, video, anchor, target);
}

export function createClockFollower(deps: FollowerDeps): ClockFollower {
  const s: FollowerState = { deps, correcting: false, lastSeekAt: 0, handledEpoch: undefined, lastPlayAttemptAt: 0, startTimer: null };
  return {
    tick: () => tick(s),
    dispose: () => {
      if (s.startTimer) clearTimeout(s.startTimer);
    },
  };
}
