import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";

const SRC = join(import.meta.dirname, "..", "src");
const ANCHOR = /<a\b[^>]*>/g;
const INTERNAL_HREF = /\bhref=\{?["'`]\//;
const NEW_TAB = /\btarget=["']_blank["']/;

function reloadsPage(source: string): boolean {
  return [...source.matchAll(ANCHOR)].some(([tag]) => INTERNAL_HREF.test(tag) && !NEW_TAB.test(tag));
}

test("internal links navigate without reloading the page", () => {
  const offenders = (readdirSync(SRC, { recursive: true }) as string[])
    .filter((name) => name.endsWith(".tsx") && reloadsPage(readFileSync(join(SRC, name), "utf8")))
    .sort();
  assert.deepEqual(offenders, []);
});
