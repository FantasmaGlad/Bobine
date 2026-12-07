import { test } from "node:test";
import assert from "node:assert/strict";
import { createClockFollower, type ClockTarget, type FollowerDeps } from "../src/lib/playback/mediaClockFollower.ts";

(globalThis as unknown as { HTMLMediaElement: object }).HTMLMediaElement = { HAVE_METADATA: 1, HAVE_FUTURE_DATA: 3 };

function fakeMedia(overrides: Partial<Record<string, unknown>> = {}) {
  const calls: string[] = [];
  const media = {
    src: "x",
    paused: true,
    ended: false,
    seeking: false,
    readyState: 4,
    currentTime: 0,
    playbackRate: 1,
    pause() {
      this.paused = true;
      calls.push("pause");
    },
    addEventListener() {},
    removeEventListener() {},
    ...overrides,
  };
  return { media: media as unknown as HTMLMediaElement, calls };
}

function follower(media: HTMLMediaElement, target: ClockTarget, now: number, played: unknown[]) {
  const deps: FollowerDeps = {
    media: () => media,
    target: () => target,
    enabled: () => true,
    rateCorrection: () => true,
    isMediaForKey: () => undefined,
    serverNow: () => now,
    tryPlay: (el) => played.push(el),
    onSeek: () => {},
  };
  return createClockFollower(deps);
}

test("en pause, le média s'arrête et rejoint la position de l'ancre", () => {
  const { media, calls } = fakeMedia({ paused: false, currentTime: 3 });
  follower(media, { anchor: { pos: 42, at_ms: 0, rate: 1, running: false }, mode: "paused" }, 1000, []).tick();
  assert.deepEqual(calls, ["pause"]);
  assert.equal(media.currentTime, 42);
});

test("un départ en retard rattrape la position puis relance la lecture", () => {
  const { media } = fakeMedia({ currentTime: 0 });
  const played: unknown[] = [];
  follower(media, { anchor: { pos: 0, at_ms: 0, rate: 1, running: true }, mode: "playing" }, 10_000, played).tick();
  assert.ok(Math.abs(media.currentTime - 10.2) < 1e-9);
  assert.deepEqual(played, [media]);
});

test("un média qui n'a pas encore ses métadonnées n'est pas touché", () => {
  const { media, calls } = fakeMedia({ readyState: 0, paused: false, currentTime: 3 });
  follower(media, { anchor: { pos: 42, at_ms: 0, rate: 1, running: true }, mode: "paused" }, 1000, []).tick();
  assert.deepEqual(calls, []);
  assert.equal(media.currentTime, 3);
});
