"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { thumbnailUrl, type CinemaVideo } from "@/lib/media/cinemaCatalog";
import { formatMinutes } from "@/lib/ui/format";
import Icon from "@/components/Icon";
import MarqueeText from "@/components/MarqueeText";
import { entryDelayMs } from "@/lib/lists/entryDelay";
import { useListWindow } from "@/lib/lists/useListWindow";

const ROW_SCROLL_FRACTION = 0.85;

function useRowArrows(itemCount: number) {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const [canScrollLeft, setCanScrollLeft] = useState(false);
  const [canScrollRight, setCanScrollRight] = useState(false);

  const updateArrows = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    setCanScrollLeft(el.scrollLeft > 4);
    setCanScrollRight(el.scrollLeft + el.clientWidth < el.scrollWidth - 4);
  }, []);

  useEffect(() => {
    updateArrows();
    const el = scrollRef.current;
    if (!el) return;
    const onResize = () => updateArrows();
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [updateArrows, itemCount]);

  const scrollBy = (direction: 1 | -1) => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollBy({ left: direction * el.clientWidth * ROW_SCROLL_FRACTION, behavior: "smooth" });
  };

  return { scrollRef, canScrollLeft, canScrollRight, updateArrows, scrollBy };
}

function RowArrow({ side, label, onClick }: { side: "left" | "right"; label: string; onClick: () => void }) {
  return (
    <button className={`cinema-row-arrow cinema-row-arrow-${side}`} onClick={onClick} aria-label={label}>
      <Icon name={side === "left" ? "chevron_left" : "chevron_right"} size={32} />
    </button>
  );
}

function CinemaCard({
  video,
  delayIndex,
  onSelect,
  onHover,
}: {
  video: CinemaVideo;
  delayIndex: number;
  onSelect: (video: CinemaVideo) => void;
  onHover: () => void;
}) {
  const thumb = thumbnailUrl(video);
  return (
    <button
      className="cinema-card"
      style={{ animationDelay: `${entryDelayMs(delayIndex)}ms` }}
      onClick={() => onSelect(video)}
      onMouseEnter={onHover}
      title={video.title}
    >
      <div className="cinema-card-thumb">
        {thumb ? (
          <img src={thumb} alt="" loading="lazy" />
        ) : (
          <div className="cinema-card-thumb-fallback">
            <Icon name="movie" size={40} color="var(--text-dim)" />
          </div>
        )}
        <span className="cinema-card-play">
          <Icon name="play_arrow" size={34} filled />
        </span>
        {video.duration_seconds ? (
          <span className="cinema-card-duration">{formatMinutes(video.duration_seconds)}</span>
        ) : null}
      </div>
      <MarqueeText text={video.title} className="cinema-card-title" />
      <span className="cinema-card-meta">{video.release ?? ""}</span>
    </button>
  );
}

const CinemaRow = React.memo(function CinemaRow({
  programName,
  items,
  rowIndex,
  onSelect,
  onHover,
  coursesCountLabel,
  accentTitle = false,
}: {
  programName: string;
  items: CinemaVideo[];
  rowIndex: number;
  onSelect: (video: CinemaVideo) => void;
  onHover: () => void;
  coursesCountLabel: string;
  accentTitle?: boolean;
}) {
  const { scrollRef, canScrollLeft, canScrollRight, updateArrows, scrollBy } = useRowArrows(items.length);
  const view = useListWindow(scrollRef, items.length, { axis: "x", itemSelector: ".cinema-card" });
  const { t } = useAppSettings();
  const onScroll = () => {
    updateArrows();
    view.onScroll();
  };

  return (
    <section className="cinema-row" style={{ animationDelay: `${entryDelayMs(rowIndex)}ms` }}>
      <div className="cinema-row-header">
        <h2 style={accentTitle ? { color: "var(--accent-text)" } : undefined}>{programName}</h2>
        <span className="cinema-row-count">{coursesCountLabel}</span>
      </div>
      <div className="cinema-row-wrap">
        {canScrollLeft && <RowArrow side="left" label={t("common.previous")} onClick={() => scrollBy(-1)} />}
        <div className="cinema-row-scroll" ref={scrollRef} onScroll={onScroll}>
          {view.start > 0 && <div aria-hidden="true" style={{ width: view.start * view.pitch - view.gap, flexShrink: 0 }} />}
          {items.slice(view.start, view.end).map((v, offset) => (
            <CinemaCard key={v.id} video={v} delayIndex={rowIndex + view.start + offset} onSelect={onSelect} onHover={onHover} />
          ))}
          {view.end < items.length && <div aria-hidden="true" style={{ width: (items.length - view.end) * view.pitch - view.gap, flexShrink: 0 }} />}
        </div>
        {canScrollRight && <RowArrow side="right" label={t("common.next")} onClick={() => scrollBy(1)} />}
      </div>
    </section>
  );
});

export default CinemaRow;
