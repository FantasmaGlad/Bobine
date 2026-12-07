"use client";

import { formatTime } from "@/lib/ui/format";
import { progressPercent, useTrackPosition, type TrackClock } from "./trackPosition";

export default function CoachTrackBlock({ label, title, clock, accent }: {
  label: string; title: string | undefined; clock: TrackClock; accent: string;
}) {
  const position = useTrackPosition(clock);
  const remaining = clock.duration ? Math.max(0, clock.duration - position) : null;
  return (
    <div className="coach-live-track-block olc-anim-in" style={{ width: "100%", maxWidth: "420px" }}>
      <span className="coach-live-track-label">
        {label}
      </span>
      <span className="coach-live-track-title">{title}</span>
      <span className="coach-live-track-time">- {formatTime(remaining)}</span>
      <div style={{ width: "100%", height: "6px", background: "var(--bg-surface-elevated)", borderRadius: "3px", overflow: "hidden", marginTop: "10px" }}>
        <div style={{ width: `${progressPercent(position, clock.duration)}%`, height: "100%", background: accent, transition: "width 0.25s linear" }} />
      </div>
    </div>
  );
}
