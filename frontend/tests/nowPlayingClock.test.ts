import { test } from "node:test";
import assert from "node:assert/strict";
import { displayedPosition, seekSettled, type ClockInput } from "../src/components/cinema/nowPlayingClock.ts";

const base: ClockInput = {
  raw: { title: "Cours", playing: true, position_seconds: 10, duration_seconds: 100 },
  playing: true,
  seek: null,
  now: 10_000,
  receivedAt: 8_000,
  previous: 0,
  dt: 0.25,
  smooth: false,
};

test("sans rapport du lecteur, la position revient à zéro", () => {
  assert.equal(displayedPosition({ ...base, raw: null }), 0);
});

test("la position rapportée avance avec le temps écoulé et s'arrête à la durée", () => {
  assert.equal(displayedPosition(base), 12);
  assert.equal(displayedPosition({ ...base, now: 200_000 }), 100);
  assert.equal(displayedPosition({ ...base, raw: { ...base.raw, playing: false } }), 10);
});

test("un saut en attente prime sur le rapport du lecteur", () => {
  const seek = { position: 50, timestamp: 9_000 };
  assert.equal(displayedPosition({ ...base, seek }), 51);
  assert.equal(displayedPosition({ ...base, seek, playing: false }), 50);
});

test("en mode lissé, la position suit l'horloge locale sans reculer de plus d'une demi-seconde", () => {
  const smooth = { ...base, smooth: true };
  assert.equal(displayedPosition({ ...smooth, previous: 11.9 }), 12.15);
  assert.equal(displayedPosition({ ...smooth, previous: 12.4 }), 12.65);
  assert.equal(displayedPosition({ ...smooth, previous: 5 }), 12);
  assert.equal(displayedPosition({ ...smooth, playing: false }), 10);
});

test("un saut est confirmé quand le lecteur le rejoint ou après 1,2 s", () => {
  const seek = { position: 40, timestamp: 10_000 };
  assert.equal(seekSettled(seek, { playing: false, position_seconds: 41 }, 10_500), true);
  assert.equal(seekSettled(seek, { playing: false, position_seconds: 10 }, 10_500), false);
  assert.equal(seekSettled(seek, { playing: false, position_seconds: 10 }, 11_300), true);
  assert.equal(seekSettled(seek, null, 10_100), false);
});
