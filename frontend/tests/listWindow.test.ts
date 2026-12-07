import assert from "node:assert/strict";
import test from "node:test";

import { dropIndex, visibleRange } from "../src/lib/lists/listWindow.ts";
import { gridSlice, stablePitch } from "../src/lib/lists/useGridWindow.ts";

test("la fenêtre couvre la vue et une marge de chaque côté", () => {
  assert.deepEqual(visibleRange(0, 420, 72, 3000, 8), [0, 14]);
  assert.deepEqual(visibleRange(7200, 420, 72, 3000, 8), [92, 114]);
  assert.deepEqual(visibleRange(215000, 420, 72, 3000, 8), [2978, 3000]);
  assert.deepEqual(visibleRange(0, 420, 72, 3, 8), [0, 3]);
  assert.deepEqual(visibleRange(0, 420, 72, 0, 8), [0, 0]);
});

test("une liste qui commence sous la vue ne monte que les lignes qui y entrent", () => {
  assert.deepEqual(visibleRange(-100, 420, 72, 3000, 8), [0, 13]);
  assert.deepEqual(visibleRange(-5000, 420, 72, 3000, 8), [0, 0]);
});

test("l'emplacement de dépôt suit l'ancien calcul par bas de ligne", () => {
  const pitch = 72;
  const rowHeight = 64;
  const count = 50;
  const bottoms = Array.from({ length: count }, (_, i) => i * pitch + rowHeight);
  const legacy = (y: number) => {
    const i = bottoms.findIndex((bottom) => y < bottom);
    return i < 0 ? count - 1 : i;
  };
  for (let y = -20; y < count * pitch + 40; y += 1) assert.equal(dropIndex(y, pitch, rowHeight, count), legacy(y), `y=${y}`);
});

test("la grille fenêtrée garde la hauteur de la grille complète", () => {
  const pitch = 99.1;
  const gap = 10;
  for (const columns of [1, 2, 3, 5]) {
    for (const count of [1, 7, 800, 801]) {
      const rows = Math.ceil(count / columns);
      const full = rows * pitch - gap;
      for (let startRow = 0; startRow < rows; startRow += 7) {
        const span = { columns, pitch, gap, startRow, endRow: startRow + 12 };
        const slice = gridSlice(span, count);
        const shownRows = Math.ceil((slice.end - slice.start) / columns);
        const parts = [slice.before, shownRows * pitch - gap, slice.after].filter((height, i) => i === 1 || height > 0);
        const height = parts.reduce((sum, part) => sum + part, 0) + gap * (parts.length - 1);
        assert.ok(Math.abs(height - full) < 1e-6, `columns=${columns} count=${count} startRow=${startRow}`);
        assert.equal(slice.start, startRow * columns);
        assert.equal(slice.end, Math.min(count, (startRow + 12) * columns));
      }
    }
  }
});

test("le pas de la grille ne bouge pas pour un écart de rendu sous-pixel", () => {
  assert.equal(stablePitch(0, 376.85), 376.85);
  assert.equal(stablePitch(376.85, 376.9), 376.85);
  assert.equal(stablePitch(376.85, 380), 380);
});
