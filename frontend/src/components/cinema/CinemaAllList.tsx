"use client";

import React, { useRef } from "react";
import { thumbnailUrl, type CinemaVideo } from "@/lib/media/cinemaCatalog";
import { formatMinutes } from "@/lib/ui/format";
import Icon from "@/components/Icon";
import MarqueeText from "@/components/MarqueeText";
import { entryDelayMs } from "@/lib/lists/entryDelay";
import { useGridWindow } from "@/lib/lists/useGridWindow";

const CinemaAllList = React.memo(function CinemaAllList({
  videos,
  onSelect,
  onHover,
}: {
  videos: CinemaVideo[];
  onSelect: (video: CinemaVideo) => void;
  onHover: () => void;
}) {
  const gridRef = useRef<HTMLDivElement | null>(null);
  const view = useGridWindow(gridRef, videos.length, ".cinema-all-item");
  return (
    <div className="cinema-all-grid" ref={gridRef}>
      {view.before > 0 && <div aria-hidden="true" style={{ gridColumn: "1 / -1", height: view.before }} />}
      {videos.slice(view.start, view.end).map((v, offset) => {
        const i = view.start + offset;
        const thumb = thumbnailUrl(v);
        const accent = "var(--accent-text)";
        return (
          <button
            key={v.id}
            className="cinema-all-item"
            style={{ animationDelay: `${entryDelayMs(i)}ms` }}
            onClick={() => onSelect(v)}
            onMouseEnter={onHover}
          >
            <div className="cinema-all-thumb">
              {thumb ? (
                <img src={thumb} alt="" loading="lazy" />
              ) : (
                <Icon name="movie" size={22} color="var(--text-dim)" />
              )}
            </div>
            <div className="cinema-all-text">
              <MarqueeText text={v.title} className="cinema-all-title" />
              <span className="cinema-all-meta" style={{ color: accent }}>
                {[v.program, formatMinutes(v.duration_seconds)].filter(Boolean).join(" · ")}
              </span>
            </div>
            <Icon name="play_circle" size={26} color="var(--text-dim)" />
          </button>
        );
      })}
      {view.after > 0 && <div aria-hidden="true" style={{ gridColumn: "1 / -1", height: view.after }} />}
    </div>
  );
});

export default CinemaAllList;
