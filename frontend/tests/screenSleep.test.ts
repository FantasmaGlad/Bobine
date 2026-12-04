import { test } from "node:test";
import assert from "node:assert/strict";
import { screenSleepDuration, screenSleepMessage } from "../src/components/settings/display/screenSleep.ts";

test("the delay reads in hours and minutes", () => {
  assert.equal(screenSleepDuration(240), "4 h");
  assert.equal(screenSleepDuration(90), "1 h 30 min");
  assert.equal(screenSleepDuration(30), "30 min");
  assert.equal(screenSleepDuration(null), "");
});

test("each status has its own message", () => {
  const info = { supported: true, turn_off_after_minutes: 240 };
  assert.deepEqual(screenSleepMessage({ ...info, status: "action" }), { key: "settingsPage.screenSleepAction", duration: "4 h" });
  assert.equal(screenSleepMessage({ ...info, status: "auto" }).key, "settingsPage.screenSleepAuto");
  assert.equal(screenSleepMessage({ supported: true, turn_off_after_minutes: null, status: "ok" }).key, "settingsPage.screenSleepOk");
});
