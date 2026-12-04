import { useLayoutEffect, useState, type RefObject } from "react";
import { OVERSCAN_ROWS, visibleRange } from "./listWindow.ts";

const DEFAULT_VIEWPORT = 600;
const PITCH_TOLERANCE_PX = 0.5;

export interface GridSpan {
  columns: number;
  pitch: number;
  gap: number;
  startRow: number;
  endRow: number;
}

export function gridSlice(span: GridSpan, count: number) {
  const rows = Math.ceil(count / span.columns);
  const endRow = Math.min(span.endRow, rows);
  return {
    start: Math.min(count, span.startRow * span.columns),
    end: Math.min(count, endRow * span.columns),
    before: span.startRow > 0 ? span.startRow * span.pitch - span.gap : 0,
    after: endRow < rows ? (rows - endRow) * span.pitch - span.gap : 0,
  };
}

function scrollParent(element: HTMLElement): HTMLElement | null {
  for (let node = element.parentElement; node; node = node.parentElement) {
    if (/(auto|scroll)/.test(getComputedStyle(node).overflowY)) return node;
  }
  return null;
}

function sameSpan(a: GridSpan, b: GridSpan): boolean {
  return a.columns === b.columns && a.pitch === b.pitch && a.gap === b.gap && a.startRow === b.startRow && a.endRow === b.endRow;
}

export function stablePitch(previous: number, measured: number): number {
  return previous > 0 && Math.abs(measured - previous) < PITCH_TOLERANCE_PX ? previous : measured;
}

function measureSpan(grid: HTMLElement, scroller: HTMLElement | null, count: number, itemSelector: string, previousPitch: number): GridSpan {
  const style = getComputedStyle(grid);
  const columns = Math.max(1, style.gridTemplateColumns.split(" ").filter(Boolean).length);
  const gap = parseFloat(style.rowGap) || 0;
  const item = grid.querySelector<HTMLElement>(itemSelector);
  const pitch = item ? stablePitch(previousPitch, item.getBoundingClientRect().height + gap) : 0;
  const top = grid.getBoundingClientRect().top - (scroller ? scroller.getBoundingClientRect().top : 0);
  const viewport = (scroller ? scroller.clientHeight : window.innerHeight) || DEFAULT_VIEWPORT;
  const [startRow, endRow] = visibleRange(Math.max(0, -top), viewport, pitch, Math.ceil(count / columns));
  return { columns, pitch, gap, startRow, endRow };
}

export function useGridWindow(gridRef: RefObject<HTMLElement | null>, count: number, itemSelector: string) {
  const [span, setSpan] = useState<GridSpan>({ columns: 1, pitch: 0, gap: 0, startRow: 0, endRow: OVERSCAN_ROWS });

  useLayoutEffect(() => {
    const grid = gridRef.current;
    if (!grid) return;
    const scroller = scrollParent(grid);
    let frame: number | null = null;
    const measure = () => {
      frame = null;
      setSpan((previous) => {
        const next = measureSpan(grid, scroller, count, itemSelector, previous.pitch);
        return sameSpan(previous, next) ? previous : next;
      });
    };
    const schedule = () => {
      if (frame === null) frame = requestAnimationFrame(measure);
    };
    measure();
    const target: HTMLElement | Window = scroller ?? window;
    target.addEventListener("scroll", schedule, { passive: true });
    const observer = new ResizeObserver(schedule);
    observer.observe(grid);
    if (scroller) observer.observe(scroller);
    return () => {
      target.removeEventListener("scroll", schedule);
      observer.disconnect();
      if (frame !== null) cancelAnimationFrame(frame);
    };
  }, [gridRef, count, itemSelector]);

  return gridSlice(span, count);
}
