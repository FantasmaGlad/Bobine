import { test } from "node:test";
import assert from "node:assert/strict";
import { CROSS_PATH_WINDOW_MS, createCrossPathGate } from "../src/lib/input/crossPath.ts";
import { createFire } from "../src/lib/input/dispatch.ts";
import { readFileSync } from "node:fs";
import {
  createNativeRemoteClaim,
  listenNative,
  NATIVE_HOLD_LIMIT_MS,
  NATIVE_INPUT_EVENT,
  readNativeInput,
  subscribeWindowInputs,
} from "../src/lib/input/native.ts";
import { REPEAT_DELAY_MS, REPEAT_RATE_MS } from "../src/lib/input/repeat.ts";
import { DEFAULT_REMOTE_BINDINGS } from "../src/lib/input/bindings/remoteBindings.ts";
import type { ServerListener } from "../src/lib/server/serverBus.ts";

const bindings = () => DEFAULT_REMOTE_BINDINGS;

function fakeClock() {
  let now = 0;
  let next = 0;
  const pending = new Map<number, { at: number; run: () => void }>();
  const timers = {
    set: (run: () => void, ms: number) => {
      pending.set(++next, { at: now + ms, run });
      return next as unknown as ReturnType<typeof setTimeout>;
    },
    clear: (timer: ReturnType<typeof setTimeout>) => void pending.delete(timer as unknown as number),
  };
  const advance = (ms: number) => {
    const end = now + ms;
    for (;;) {
      const due = [...pending.entries()].filter(([, t]) => t.at <= end).sort((a, b) => a[1].at - b[1].at)[0];
      if (!due) break;
      pending.delete(due[0]);
      now = due[1].at;
      due[1].run();
    }
    now = end;
  };
  return { timers, advance, now: () => now, pending: () => pending.size };
}

function fakeBus() {
  const listeners = new Set<ServerListener>();
  return {
    subscribe: (listener: ServerListener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    send: (source: string, state: string) => listeners.forEach((l) => l({ event: "native_input", source, state })),
    size: () => listeners.size,
  };
}

test("seuls les messages d'entrée native bien formés sont lus", () => {
  assert.deepEqual(readNativeInput({ event: "native_input", source: "pad:0", state: "press" }), { source: "pad:0", state: "press" });
  assert.equal(readNativeInput({ event: "state_change", source: "pad:0", state: "press" }), null);
  assert.equal(readNativeInput({ event: "native_input", source: 3, state: "press" }), null);
  assert.equal(readNativeInput({ event: "native_input", source: "pad:0", state: "held" }), null);
});

test("une même action venue des deux chemins ne joue qu'une fois", () => {
  const allows = createCrossPathGate();
  assert.equal(allows("enter", "browser", 0), true);
  assert.equal(allows("enter", "native", 20), false);
  assert.equal(allows("enter", "browser", 40), true);
  assert.equal(allows("enter", "native", 40 + CROSS_PATH_WINDOW_MS), true);
  assert.equal(allows("enter", "native", 50 + CROSS_PATH_WINDOW_MS), true);
  assert.equal(allows("left", "browser", 60 + CROSS_PATH_WINDOW_MS), true);
});

test("une touche de télécommande joue à l'appui et à la répétition, pas au relâché", () => {
  const clock = fakeClock();
  const bus = fakeBus();
  const played: string[] = [];
  const fire = createFire(() => ({ play_pause: () => played.push("play_pause") }), clock.now);
  const stop = listenNative(fire, bindings, bus.subscribe, clock.timers);
  bus.send("key:MediaPlayPause", "press");
  clock.advance(400);
  bus.send("key:MediaPlayPause", "repeat");
  bus.send("key:MediaPlayPause", "release");
  bus.send("key:Unbound", "press");
  assert.deepEqual(played, ["play_pause", "play_pause"]);
  stop();
  assert.equal(bus.size(), 0);
});

test("la croix d'une manette se répète tant qu'elle est tenue", () => {
  const clock = fakeClock();
  const bus = fakeBus();
  const fired: number[] = [];
  const stop = listenNative(createFire(() => ({ up: () => fired.push(clock.now()) }), clock.now), bindings, bus.subscribe, clock.timers);
  bus.send("pad:12", "press");
  clock.advance(REPEAT_DELAY_MS + 2 * REPEAT_RATE_MS);
  bus.send("pad:12", "release");
  clock.advance(1000);
  assert.deepEqual(fired, [0, REPEAT_DELAY_MS, REPEAT_DELAY_MS + REPEAT_RATE_MS, REPEAT_DELAY_MS + 2 * REPEAT_RATE_MS]);
  assert.equal(clock.pending(), 0);
  stop();
});

test("un relâché perdu n'entretient pas la répétition au-delà de la borne", () => {
  const clock = fakeClock();
  const bus = fakeBus();
  let count = 0;
  const stop = listenNative(createFire(() => ({ down: () => count++ }), clock.now), bindings, bus.subscribe, clock.timers);
  bus.send("pad:13", "press");
  clock.advance(NATIVE_HOLD_LIMIT_MS * 2);
  assert.equal(clock.pending(), 0);
  assert.ok(count > 100 && count <= 1 + Math.ceil((NATIVE_HOLD_LIMIT_MS - REPEAT_DELAY_MS) / REPEAT_RATE_MS));
  bus.send("pad:14", "press");
  stop();
  assert.equal(clock.pending(), 0);
});

test("un bouton de manette déjà vu par le navigateur n'est pas rejoué", () => {
  const clock = fakeClock();
  const bus = fakeBus();
  let count = 0;
  const fire = createFire(() => ({ enter: () => count++ }), clock.now);
  const stop = listenNative(fire, bindings, bus.subscribe, clock.timers);
  fire(["enter"], "browser");
  clock.advance(30);
  bus.send("pad:0", "press");
  assert.equal(count, 1);
  stop();
});

test("un bouton de manette relayé par Android joue l'action liée", () => {
  const clock = fakeClock();
  const target = new EventTarget();
  const played: string[] = [];
  const fire = createFire(() => ({ play_pause: () => played.push("play_pause") }), clock.now);
  const stop = listenNative(fire, bindings, (listener) => subscribeWindowInputs(listener, target), clock.timers);
  const send = (detail: unknown) => target.dispatchEvent(new CustomEvent(NATIVE_INPUT_EVENT, { detail }));
  send({ event: "native_input", source: "pad:2", state: "press" });
  send({ event: "native_input", source: "pad:2", state: "release" });
  send(null);
  send("pad:2");
  assert.deepEqual(played, ["play_pause"]);
  stop();
  send({ event: "native_input", source: "pad:2", state: "press" });
  assert.deepEqual(played, ["play_pause"]);
});

test("Android capte les boutons tant qu'au moins une page les écoute", () => {
  const pushed: boolean[] = [];
  const claim = createNativeRemoteClaim((enabled) => pushed.push(enabled));
  const first = claim();
  const second = claim();
  first();
  first();
  assert.deepEqual(pushed, [true]);
  second();
  assert.deepEqual(pushed, [true, false]);
});

test("Android et le frontend nomment le même événement", () => {
  const kotlin = readFileSync(new URL("../../android/app/src/main/java/com/bobine/app/bridge/NativeRemote.kt", import.meta.url), "utf8");
  assert.match(kotlin, new RegExp(`NATIVE_INPUT_EVENT = "${NATIVE_INPUT_EVENT}"`));
});
