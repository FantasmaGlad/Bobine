import assert from "node:assert/strict";
import test from "node:test";

import { createServerBus, type ServerMessage } from "../src/lib/server/serverBus.ts";

class FakeSocket {
  sent: string[] = [];
  closed = false;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  send(data: string) {
    this.sent.push(data);
  }
  close() {
    if (this.closed) return;
    this.closed = true;
    this.onclose?.();
  }
  receive(message: ServerMessage) {
    this.onmessage?.({ data: JSON.stringify(message) });
  }
}

function harness() {
  const sockets: FakeSocket[] = [];
  const pending = new Map<number, () => void>();
  let next = 0;
  const timers = {
    set: (run: () => void) => {
      next += 1;
      pending.set(next, run);
      return next as unknown as ReturnType<typeof setTimeout>;
    },
    clear: (timer: ReturnType<typeof setTimeout>) => void pending.delete(timer as unknown as number),
  };
  const flush = () => {
    const runs = [...pending.values()];
    pending.clear();
    runs.forEach((run) => run());
  };
  const subscribe = createServerBus(() => {
    const socket = new FakeSocket();
    sockets.push(socket);
    return socket as unknown as WebSocket;
  }, timers);
  return { sockets, subscribe, flush };
}

test("every listener of a tab shares one connection", () => {
  const { sockets, subscribe } = harness();
  const a: ServerMessage[] = [];
  const b: ServerMessage[] = [];
  subscribe((m) => a.push(m));
  subscribe((m) => b.push(m));
  assert.equal(sockets.length, 1);
  sockets[0].onopen?.();
  sockets[0].receive({ event: "settings_saved" });
  assert.deepEqual(a, [{ event: "settings_saved" }]);
  assert.deepEqual(b, [{ event: "settings_saved" }]);
  assert.deepEqual(sockets[0].sent, [JSON.stringify({ command: "subscribe", params: { channels: [] } })]);
});

test("the bus answers pings without passing them on", () => {
  const { sockets, subscribe } = harness();
  const seen: ServerMessage[] = [];
  subscribe((m) => seen.push(m));
  sockets[0].receive({ event: "ping" });
  assert.deepEqual(sockets[0].sent, [JSON.stringify({ command: "pong" })]);
  assert.deepEqual(seen, []);
});

test("a listener that joins late still learns the server boot", () => {
  const { sockets, subscribe } = harness();
  subscribe(() => {});
  sockets[0].receive({ event: "boot_id", boot_id: "b1" });
  const late: ServerMessage[] = [];
  subscribe((m) => late.push(m));
  assert.deepEqual(late, [{ event: "boot_id", boot_id: "b1" }]);
});

test("the connection closes once nobody listens and survives a route change", () => {
  const { sockets, subscribe, flush } = harness();
  const leave = subscribe(() => {});
  leave();
  subscribe(() => {});
  flush();
  assert.equal(sockets.length, 1);
  assert.equal(sockets[0].closed, false);
  const { sockets: others, subscribe: again, flush: settle } = harness();
  again(() => {})();
  settle();
  assert.equal(others[0].closed, true);
  settle();
  assert.equal(others.length, 1);
});

test("a lost connection reconnects while someone listens", () => {
  const { sockets, subscribe, flush } = harness();
  subscribe(() => {});
  sockets[0].close();
  flush();
  assert.equal(sockets.length, 2);
});
