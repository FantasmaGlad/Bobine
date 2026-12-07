import assert from "node:assert/strict";
import test from "node:test";

import { proposeNames } from "../src/lib/media/mediaNames.ts";

function fakeServer(calls: string[][]): typeof fetch {
  return (async (_url: string, init?: RequestInit) => {
    const { names } = JSON.parse(String(init?.body)) as { names: string[] };
    calls.push(names);
    return new Response(JSON.stringify(names.map((name) => ({ title: name.toUpperCase(), program: "P", release: "1" }))));
  }) as typeof fetch;
}

test("les noms viennent du serveur, par lots de 200 au plus, dans l'ordre", async () => {
  const calls: string[][] = [];
  const names = Array.from({ length: 450 }, (_, i) => `n${i}`);
  const proposed = await proposeNames("video", names, fakeServer(calls));
  assert.deepEqual(calls.map((batch) => batch.length), [200, 200, 50]);
  assert.equal(proposed.length, 450);
  assert.equal(proposed[449].title, "N449");
});

test("serveur injoignable : le nom du fichier sans extension, sans programme", async () => {
  const failing = (async () => { throw new TypeError("réseau"); }) as typeof fetch;
  const warn = console.warn;
  console.warn = () => {};
  try {
    assert.deepEqual(await proposeNames("audio", ["Cours 3.m4a"], failing), [{ title: "Cours 3", program: "", release: "" }]);
  } finally {
    console.warn = warn;
  }
});

test("aucun nom : aucune requête", async () => {
  const calls: string[][] = [];
  assert.deepEqual(await proposeNames("video", [], fakeServer(calls)), []);
  assert.equal(calls.length, 0);
});
