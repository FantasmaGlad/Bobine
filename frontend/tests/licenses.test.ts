import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";

import { writeLicenses } from "../scripts/licenses.mjs";

test("every package carries the notice, the copyleft texts and the text of each web dependency", () => {
  const target = join(mkdtempSync(join(tmpdir(), "bobine-licenses-")), "licenses");
  const names = writeLicenses(target);
  assert.deepEqual(readdirSync(target).sort(), [...names].sort());
  const { dependencies } = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));
  const expected = ["NOTICE.md", "Bobine-MIT.txt", "GPL-3.0.txt", "LGPL-2.1.txt", "LGPL-3.0.txt", "MPL-2.0.txt", ...Object.keys(dependencies).map((name) => `${name}.txt`)];
  for (const name of expected) assert.ok(names.includes(name), name);
  assert.match(readFileSync(join(target, "geist.txt"), "utf8"), /SIL Open Font License/i);
  assert.match(readFileSync(join(target, "material-symbols.txt"), "utf8"), /Apache License/);
});
