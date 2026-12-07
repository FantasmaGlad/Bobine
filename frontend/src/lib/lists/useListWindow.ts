import { useCallback, useEffect, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { visibleRange } from "@/lib/lists/listWindow";

const DEFAULT_PITCH = 72;
const DEFAULT_VIEWPORT = 600;

export interface ListWindowOptions {
  axis?: "x" | "y";
  itemSelector?: string;
}

export function useListWindow(containerRef: RefObject<HTMLElement | null>, count: number, { axis = "y", itemSelector = '[role="listitem"]' }: ListWindowOptions = {}) {
  const horizontal = axis === "x";
  const [offset, setOffset] = useState(0);
  const [viewport, setViewport] = useState(0);
  const [pitch, setPitch] = useState(DEFAULT_PITCH);
  const [gap, setGap] = useState(0);
  const frameRef = useRef<number | null>(null);
  const hasRows = count > 0;

  useLayoutEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const measure = () => {
      const style = getComputedStyle(container);
      const itemGap = parseFloat(horizontal ? style.columnGap : style.rowGap) || 0;
      const item = container.querySelector<HTMLElement>(itemSelector);
      setViewport(horizontal ? container.clientWidth : container.clientHeight);
      setGap(itemGap);
      if (item) setPitch((horizontal ? item.offsetWidth : item.offsetHeight) + itemGap);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(container);
    return () => observer.disconnect();
  }, [containerRef, hasRows, horizontal, itemSelector]);

  useEffect(() => () => {
    if (frameRef.current !== null) cancelAnimationFrame(frameRef.current);
  }, []);

  const onScroll = useCallback(() => {
    if (frameRef.current !== null) return;
    frameRef.current = requestAnimationFrame(() => {
      frameRef.current = null;
      const container = containerRef.current;
      setOffset((horizontal ? container?.scrollLeft : container?.scrollTop) ?? 0);
    });
  }, [containerRef, horizontal]);

  const [start, end] = visibleRange(offset, viewport || DEFAULT_VIEWPORT, pitch, count);
  return { start, end, pitch, gap, onScroll };
}
