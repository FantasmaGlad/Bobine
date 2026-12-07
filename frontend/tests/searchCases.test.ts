import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { highlightSegments, matchesQuery, queryTokens, type TextSegment } from "../src/lib/media/searchText.ts";

interface Cases {
  words: [string, string[]][];
  match: [string, string, boolean][];
  highlight: [string, string, TextSegment[]][];
}

const cases: Cases = JSON.parse(readFileSync(new URL("./search-cases.json", import.meta.url), "utf8"));

test("mots de la requête : mêmes cas que le serveur", () => {
  for (const [text, expected] of cases.words) assert.deepEqual(queryTokens(text), expected, text);
});

test("correspondance : mêmes cas que le moteur du serveur", () => {
  for (const [text, typed, expected] of cases.match) assert.equal(matchesQuery(text, typed), expected, `${text} / ${typed}`);
});

test("surlignage : mêmes segments que le serveur", () => {
  for (const [text, typed, expected] of cases.highlight) assert.deepEqual(highlightSegments(text, typed), expected, `${text} / ${typed}`);
});
