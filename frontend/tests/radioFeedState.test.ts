import { test } from "node:test";
import assert from "node:assert/strict";
import { decayLevels, feedChannel, LEVEL_STALE_MS } from "../src/lib/radio/radioFeedState.ts";
import { clampMix } from "../src/lib/radio/radioMix.ts";
import { clampSound } from "../src/lib/radio/radioSound.ts";

test("un rapport vide donne une voie à l'arrêt avec le mélange et le son par défaut", () => {
  assert.deepEqual(feedChannel(undefined), {
    playing: false,
    title: null,
    mix: clampMix(undefined),
    sound: clampSound(undefined),
    route: null,
  });
});

test("le titre et la lecture viennent du rapport de la voie", () => {
  const channel = feedChannel({ playing: 1, current_track: { title: "Morceau" } });
  assert.equal(channel.playing, true);
  assert.equal(channel.title, "Morceau");
});

test("des niveaux récents restent tels quels et l'objet n'est pas recréé", () => {
  const levels = { radio_cable: { music: 40 } };
  assert.equal(decayLevels(levels, { radio_cable: 1000 }, 1000 + LEVEL_STALE_MS), levels);
});

test("des niveaux périmés retombent vers zéro par paliers", () => {
  const levels = { radio_cable: { music: 40, announcements: 5 }, radio_network: { music: 30 } };
  const next = decayLevels(levels, { radio_cable: 0, radio_network: 10_000 }, 10_000);
  assert.deepEqual(next, { radio_cable: { music: 28, announcements: 0 }, radio_network: { music: 30 } });
});

test("les voies inconnues sont ignorées", () => {
  const levels = { radio_cable: { music: 40 }, autre: { music: 40 } } as Parameters<typeof decayLevels>[0];
  assert.deepEqual(decayLevels(levels, {}, 10_000), { radio_cable: { music: 28 } });
});
