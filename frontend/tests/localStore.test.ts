import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";

import { readLocal, writeLocal } from "../src/lib/api/localStore.ts";

const SRC = join(import.meta.dirname, "..", "src");
const STORAGE_OWNERS = ["app/layout.tsx", "lib/api/localStore.ts"];

test("local preferences are read and written in one place", () => {
  const owners = (readdirSync(SRC, { recursive: true }) as string[])
    .filter((name) => /\.tsx?$/.test(name) && /\blocalStorage\b/.test(readFileSync(join(SRC, name), "utf8")))
    .map((name) => name.split("\\").join("/"))
    .sort();
  assert.deepEqual(owners, STORAGE_OWNERS);
});

test("an unavailable storage is reported and tolerated", (t) => {
  const warnings: unknown[][] = [];
  t.mock.method(console, "warn", (...args: unknown[]) => void warnings.push(args));
  const blocked = () => {
    throw new Error("blocked");
  };
  const scope = globalThis as { window?: unknown };
  scope.window = { localStorage: { getItem: blocked, setItem: blocked, removeItem: blocked } };
  try {
    assert.equal(readLocal("k"), null);
    writeLocal("k", "v");
    writeLocal("k", null);
  } finally {
    delete scope.window;
  }
  assert.equal(warnings.length, 3);
});

test("a stored value round-trips and null removes it", () => {
  const store = new Map<string, string>();
  const scope = globalThis as { window?: unknown };
  scope.window = { localStorage: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v), removeItem: (k: string) => void store.delete(k) } };
  try {
    writeLocal("k", "grid");
    assert.equal(readLocal("k"), "grid");
    writeLocal("k", null);
    assert.equal(readLocal("k"), null);
  } finally {
    delete scope.window;
  }
});
