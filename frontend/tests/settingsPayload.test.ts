import assert from "node:assert/strict";
import test from "node:test";

import { readLook } from "../src/lib/settings/payload.ts";

test("un changement de réglages diffusé porte l'attente entre deux cours", () => {
  assert.equal(readLook({ event: "settings_change", wait_time_between_courses: 7 }).waitTimeBetweenCourses, 7);
  assert.equal(readLook({ event: "settings_change", theme: "clair" }).waitTimeBetweenCourses, undefined);
});
