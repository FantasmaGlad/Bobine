"use client";

import React, { useRef } from "react";

import { useGridWindow } from "@/lib/lists/useGridWindow";

interface Props<T> {
  items: T[];
  itemSelector: string;
  className: string;
  render: (item: T) => React.ReactNode;
}

export default function WindowedCards<T>({ items, itemSelector, className, render }: Props<T>) {
  const ref = useRef<HTMLDivElement>(null);
  const view = useGridWindow(ref, items.length, itemSelector);
  return (
    <div className={className} ref={ref}>
      {view.before > 0 && <div aria-hidden="true" style={{ gridColumn: "1 / -1", height: view.before, flexShrink: 0 }} />}
      {items.slice(view.start, view.end).map(render)}
      {view.after > 0 && <div aria-hidden="true" style={{ gridColumn: "1 / -1", height: view.after, flexShrink: 0 }} />}
    </div>
  );
}
