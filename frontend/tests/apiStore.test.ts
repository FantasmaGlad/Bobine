import { test } from "node:test";
import assert from "node:assert/strict";
import { createApiStore, HttpStatusError } from "../src/lib/api/apiStore.ts";

function scriptedLoad() {
  const calls: string[] = [];
  const pending: Array<{ resolve: (value: unknown) => void; reject: (error: unknown) => void }> = [];
  const load = (path: string) => {
    calls.push(path);
    return new Promise<unknown>((resolve, reject) => { pending.push({ resolve, reject }); });
  };
  const tick = () => new Promise((r) => setTimeout(r, 0));
  return { load, calls, pending, tick };
}

test("a path stays unknown until its first answer, then every reader sees it at once", async () => {
  const { load, pending, tick } = scriptedLoad();
  const store = createApiStore(load);
  let notified = 0;
  store.subscribe("/videos", () => { notified++; });
  assert.equal(store.read("/videos").data, undefined);
  const done = store.revalidate("/videos");
  pending.shift()!.resolve([1, 2]);
  await done;
  await tick();
  assert.deepEqual(store.read("/videos").data, [1, 2]);
  assert.equal(store.read("/videos").failure, null);
  assert.equal(notified, 1);
});

test("revalidations of one path during a request merge into one follow-up request", async () => {
  const { load, calls, pending, tick } = scriptedLoad();
  const store = createApiStore(load);
  void store.revalidate("/playlists");
  void store.revalidate("/playlists");
  void store.revalidate("/playlists");
  assert.equal(calls.length, 1);
  pending.shift()!.resolve(["old"]);
  await tick();
  assert.equal(calls.length, 2);
  pending.shift()!.resolve(["new"]);
  await tick();
  assert.deepEqual(store.read("/playlists").data, ["new"]);
});

test("a failed request keeps the data already shown and says how it failed", async () => {
  const { load, pending, tick } = scriptedLoad();
  const store = createApiStore(load);
  void store.revalidate("/audio");
  pending.shift()!.resolve(["course"]);
  await tick();
  const warn = console.warn;
  console.warn = () => {};
  try {
    void store.revalidate("/audio");
    pending.shift()!.reject(new HttpStatusError(500));
    await tick();
    assert.deepEqual(store.read("/audio"), { data: ["course"], failure: "http" });
    void store.revalidate("/audio");
    pending.shift()!.reject(new TypeError("Failed to fetch"));
    await tick();
    assert.deepEqual(store.read("/audio"), { data: ["course"], failure: "network" });
  } finally {
    console.warn = warn;
  }
});

test("a local change is shown at once and clears an earlier failure", () => {
  const store = createApiStore(() => Promise.resolve([]));
  store.update<number[]>("/visuals", (current) => [...(current ?? []), 7]);
  assert.deepEqual(store.read("/visuals"), { data: [7], failure: null });
});

test("past its capacity the store forgets the oldest paths nobody displays", () => {
  const store = createApiStore(() => Promise.resolve(null), 2);
  const stop = store.subscribe("/shown", () => {});
  store.update("/shown", () => "a");
  store.update("/old", () => "b");
  store.update("/recent", () => "c");
  assert.equal(store.read("/shown").data, "a");
  assert.equal(store.read("/old").data, undefined);
  assert.equal(store.read("/recent").data, "c");
  stop();
  store.update("/latest", () => "d");
  assert.equal(store.read("/shown").data, undefined);
  assert.equal(store.read("/latest").data, "d");
});
