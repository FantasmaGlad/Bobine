import assert from "node:assert/strict";
import test from "node:test";

import { keptTracks, missingPage, reachedEnd } from "../src/lib/radio/radioQueue.ts";

const loaded = { revision: 4, first: 3, tracks: ["c", "d", "e"], ended: false };

test("file : même révision, la piste suivante fait glisser la page sans la relire", () => {
  assert.equal(keptTracks(loaded, 4, 3), loaded.tracks);
  assert.deepEqual(keptTracks(loaded, 4, 4), ["d", "e"]);
  assert.deepEqual(keptTracks(loaded, 4, 6), []);
});

test("file : révision changée, retour en arrière ou saut au-delà, tout est relu", () => {
  assert.deepEqual(keptTracks(loaded, 5, 3), []);
  assert.deepEqual(keptTracks(loaded, 4, 2), []);
  assert.deepEqual(keptTracks(loaded, 4, 7), []);
});

test("file : la page manquante est bornée par le reste de la file et par le plafond du serveur", () => {
  assert.equal(missingPage(0, 100, 250), 100);
  assert.equal(missingPage(100, 100, 250), 0);
  assert.equal(missingPage(240, 300, 250), 10);
  assert.equal(missingPage(0, 5000, 3000), 1000);
  assert.equal(missingPage(3, 100, 0), 0);
});

test("file : une page plus courte que demandée arrête la lecture tant que la révision tient", () => {
  const short = { ...loaded, ended: true };
  assert.equal(reachedEnd(loaded, 4, 3), false);
  assert.equal(reachedEnd(short, 4, 3), true);
  assert.equal(reachedEnd(short, 4, 5), true);
  assert.equal(reachedEnd(short, 5, 3), false);
  assert.equal(reachedEnd(short, 4, 2), false);
  assert.equal(reachedEnd(short, 4, 7), false);
});
