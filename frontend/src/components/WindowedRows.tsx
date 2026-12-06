import React from "react";

interface RowWindow {
  start: number;
  end: number;
  pitch: number;
  gap: number;
}

export default function WindowedRows<T>({ view, items, children }: { view: RowWindow; items: T[]; children: (item: T, index: number) => React.ReactNode }) {
  const spacer = (rows: number) => <div aria-hidden="true" style={{ height: rows * view.pitch - view.gap, flexShrink: 0 }} />;
  return (
    <>
      {view.start > 0 && spacer(view.start)}
      {items.slice(view.start, view.end).map((item, offset) => children(item, view.start + offset))}
      {view.end < items.length && spacer(items.length - view.end)}
    </>
  );
}
