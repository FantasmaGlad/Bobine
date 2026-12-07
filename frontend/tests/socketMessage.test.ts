import assert from "node:assert/strict";
import { test } from "node:test";
import { readSocketMessage } from "../src/lib/server/socketMessage.ts";

function capture(run: () => void): unknown[][] {
  const logged: unknown[][] = [];
  const original = console.error;
  console.error = (...args: unknown[]) => { logged.push(args); };
  try { run(); } finally { console.error = original; }
  return logged;
}

test("un message valide est transmis sans journal", () => {
  const seen: unknown[] = [];
  const logged = capture(() => readSocketMessage('{"event":"ping"}', "socket", (message) => seen.push(message.event)));
  assert.deepEqual(seen, ["ping"]);
  assert.equal(logged.length, 0);
});

test("un message illisible est journalisé avec son libellé", () => {
  const logged = capture(() => readSocketMessage("{pas du json", "Message invalide", () => assert.fail("non appelé")));
  assert.equal(logged.length, 1);
  assert.equal(logged[0][0], "Message invalide");
});

test("une erreur du traitement est journalisée au lieu d'être avalée", () => {
  const logged = capture(() => readSocketMessage('{"event":"state_change"}', "Flux radio", () => { throw new TypeError("son invalide"); }));
  assert.equal(logged.length, 1);
  assert.ok(logged[0][1] instanceof TypeError);
});
