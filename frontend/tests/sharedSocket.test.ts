import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";

const SRC = join(import.meta.dirname, "..", "src");
const SOCKET_OPENERS = ["lib/playback/playbackLink.ts", "lib/radio/useRadioFeed.ts", "lib/server/serverBus.ts"];

test("server events reach a tab through one shared connection", () => {
  const openers = (readdirSync(SRC, { recursive: true }) as string[])
    .filter((name) => /\.tsx?$/.test(name) && /\bnew WebSocket\s*\(/.test(readFileSync(join(SRC, name), "utf8")))
    .map((name) => name.split("\\").join("/"))
    .sort();
  assert.deepEqual(openers, SOCKET_OPENERS);
});
