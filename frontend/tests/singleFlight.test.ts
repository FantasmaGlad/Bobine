import { test } from "node:test";
import assert from "node:assert/strict";
import { singleFlight } from "../src/lib/api/singleFlight.ts";

function deferredRuns() {
  const resolvers: Array<() => void> = [];
  const run = () => new Promise<void>((resolve) => { resolvers.push(resolve); });
  const settle = async () => { resolvers.shift()?.(); await new Promise((r) => setTimeout(r, 0)); };
  return { run, resolvers, settle };
}

test("requests made during a load are merged into one reload after it", async () => {
  const { run, resolvers, settle } = deferredRuns();
  const flight = singleFlight();
  const first = flight(run);
  void flight(run);
  void flight(run);
  void flight(run);
  assert.equal(resolvers.length, 1);
  await settle();
  assert.equal(resolvers.length, 1);
  await settle();
  await first;
  assert.equal(resolvers.length, 0);
});

test("never two loads at once, so an older answer cannot land last", async () => {
  let active = 0;
  let peak = 0;
  const flight = singleFlight();
  const run = async () => {
    active += 1;
    peak = Math.max(peak, active);
    await new Promise((r) => setTimeout(r, 1));
    active -= 1;
  };
  await Promise.all([flight(run), flight(run), flight(run)]);
  assert.equal(peak, 1);
});

test("a failed load does not block the next one", async () => {
  let calls = 0;
  const flight = singleFlight();
  const run = async () => {
    calls += 1;
    if (calls === 1) throw new Error("offline");
  };
  await assert.rejects(flight(run));
  await flight(run);
  assert.equal(calls, 2);
});

test("the reload after a load uses the newest request", async () => {
  const flight = singleFlight();
  const seen: string[] = [];
  const load = (query: string) => async () => {
    seen.push(query);
    await new Promise((r) => setTimeout(r, 1));
  };
  const first = flight(load("a"));
  void flight(load("ab"));
  void flight(load("abc"));
  await first;
  assert.deepEqual(seen, ["a", "abc"]);
});

test("the library list and programs load through a single flight", async () => {
  const { readFileSync } = await import("node:fs");
  const source = readFileSync(new URL("../src/components/library/useLibraryData.ts", import.meta.url), "utf8");
  const store = readFileSync(new URL("../src/lib/api/apiStore.ts", import.meta.url), "utf8");
  assert.match(source, /const \[searches\] = useState\(singleFlight\);/);
  assert.match(source, /useApiList<Video>\(`\/videos\?\$\{query\}`, NO_EVENTS, searches\)/);
  assert.match(source, /useApiList<string>\("\/videos\/programs"\)/);
  assert.match(store, /flight = singleFlight\(\);/);
});
