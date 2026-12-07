import { test } from "node:test";
import assert from "node:assert/strict";
import { scheduleSaveError } from "../src/lib/schedule/scheduleErrors.ts";

const t = (key: string) => `[${key}]`;

test("un chevauchement de fenêtres radio est dit dans la langue de l'interface", () => {
  const body = { detail: { code: "schedule_overlap", message: "Cette fenêtre radio chevauche…", schedule_id: 4 } };
  assert.equal(scheduleSaveError(body, t), "[schedule.radioOverlapError]");
});

test("les autres refus gardent le message du serveur, sinon le texte générique", () => {
  assert.equal(scheduleSaveError({ detail: { code: "invalid", message: "Heure invalide" } }, t), "Heure invalide");
  assert.equal(scheduleSaveError(null, t), "[schedule.saveError]");
});
