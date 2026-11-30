export type Direction = "left" | "right" | "up" | "down";

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

const EDGE_TOLERANCE = 2;
const NO_OVERLAP_PENALTY = 1000;

function overlap(aStart: number, aEnd: number, bStart: number, bEnd: number): number {
  return Math.max(0, Math.min(aEnd, bEnd) - Math.max(aStart, bStart));
}

export function pickNeighbor(from: Box, candidates: readonly Box[], direction: Direction): number {
  const horizontal = direction === "left" || direction === "right";
  let best = -1;
  let bestScore = Infinity;

  candidates.forEach((box, index) => {
    if (box === from) return;
    let gap: number;
    if (direction === "right") gap = box.left - from.right;
    else if (direction === "left") gap = from.left - box.right;
    else if (direction === "down") gap = box.top - from.bottom;
    else gap = from.top - box.bottom;
    if (gap < -EDGE_TOLERANCE) {
      const fromCenter = horizontal ? (from.left + from.right) / 2 : (from.top + from.bottom) / 2;
      const boxCenter = horizontal ? (box.left + box.right) / 2 : (box.top + box.bottom) / 2;
      const ahead = direction === "right" || direction === "down" ? boxCenter > fromCenter + EDGE_TOLERANCE : boxCenter < fromCenter - EDGE_TOLERANCE;
      if (!ahead) return;
      gap = 0;
    }
    const crossOverlap = horizontal
      ? overlap(from.top, from.bottom, box.top, box.bottom)
      : overlap(from.left, from.right, box.left, box.right);
    const fromCross = horizontal ? (from.top + from.bottom) / 2 : (from.left + from.right) / 2;
    const boxCross = horizontal ? (box.top + box.bottom) / 2 : (box.left + box.right) / 2;
    const crossDistance = Math.abs(boxCross - fromCross);
    const score = Math.max(0, gap) + crossDistance * 2 + (crossOverlap > 0 ? 0 : NO_OVERLAP_PENALTY);
    if (score < bestScore) {
      bestScore = score;
      best = index;
    }
  });
  return best;
}

export function pickEntryPoint(candidates: readonly Box[]): number {
  let best = -1;
  let bestScore = Infinity;
  candidates.forEach((box, index) => {
    const score = box.top * 2 + box.left;
    if (score < bestScore) {
      bestScore = score;
      best = index;
    }
  });
  return best;
}

const CENTRE_MIN_OFFSET = 6;
const CENTRE_CROSS_WEIGHT = 2.2;

export function centreDistance(direction: Direction, dx: number, dy: number): number | null {
  switch (direction) {
    case "left":
      return dx < -CENTRE_MIN_OFFSET ? -dx + Math.abs(dy) * CENTRE_CROSS_WEIGHT : null;
    case "right":
      return dx > CENTRE_MIN_OFFSET ? dx + Math.abs(dy) * CENTRE_CROSS_WEIGHT : null;
    case "up":
      return dy < -CENTRE_MIN_OFFSET ? -dy + Math.abs(dx) * CENTRE_CROSS_WEIGHT : null;
    case "down":
      return dy > CENTRE_MIN_OFFSET ? dy + Math.abs(dx) * CENTRE_CROSS_WEIGHT : null;
  }
}

export function pickNearestCentre(candidates: readonly Box[], from: number, direction: Direction): number {
  const ox = (candidates[from].left + candidates[from].right) / 2;
  const oy = (candidates[from].top + candidates[from].bottom) / 2;
  let best = -1;
  let bestScore = Infinity;
  candidates.forEach((box, index) => {
    if (index === from) return;
    const score = centreDistance(direction, (box.left + box.right) / 2 - ox, (box.top + box.bottom) / 2 - oy);
    if (score !== null && score < bestScore) {
      bestScore = score;
      best = index;
    }
  });
  return best;
}
