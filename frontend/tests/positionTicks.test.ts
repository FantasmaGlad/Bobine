import { test } from "node:test";
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

const SRC = join(import.meta.dirname, "..", "src");
const SOCKET_OWNERS = /\buse(?:Radio|Playback)Socket\s*\(/;
const TICKING = /\buse(?:InterpolatedPosition|TrackPosition)\s*\(/;

const sources = (readdirSync(SRC, { recursive: true }) as string[])
  .filter((name) => name.endsWith(".tsx") || name.endsWith(".ts"))
  .map((name) => ({ name, text: readFileSync(join(SRC, name), "utf8") }));

test("the interpolated position ticks only in the leaves that display it", () => {
  const offenders = sources
    .filter(({ name, text }) => TICKING.test(text) && (SOCKET_OWNERS.test(text) || relative(SRC, join(SRC, name)).startsWith("app")))
    .map(({ name }) => name);
  assert.deepEqual(offenders, []);
});

test("the interpolated position is still displayed somewhere", () => {
  assert.ok(sources.some(({ name, text }) => TICKING.test(text) && !/(useInterpolatedPosition|trackPosition)\.ts$/.test(name)));
});
