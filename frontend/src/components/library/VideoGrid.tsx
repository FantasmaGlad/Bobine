"use client";

import { useRef } from "react";

import Icon from "@/components/Icon";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { useGridWindow } from "@/lib/lists/useGridWindow";

import { thumbnailUrl } from "@/lib/media/thumbnail";
import { formatDuration, programGroups } from "./media";
import type { Selection } from "./selection";
import type { Video } from "./types";

interface Props {
  videos: Video[];
  selection: Selection;
  onOpen: (video: Video) => void;
}

function VideoCard({ video, selected, onToggle, onOpen }: { video: Video; selected: boolean; onToggle: () => void; onOpen: () => void }) {
  const { t } = useAppSettings();
  const thumb = thumbnailUrl(video.thumbnail_path);
  return (
    <div className={`video-card program-autre${selected ? " selected" : ""}`} onClick={onOpen}>
      <div className="thumbnail-wrapper">
        <input type="checkbox" className="card-select-checkbox" checked={selected} onClick={(e) => e.stopPropagation()} onChange={onToggle} />
        {thumb ? (
          <img src={thumb} alt={video.title} className="card-thumbnail" />
        ) : (
          <div style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%", background: "var(--bg-surface-elevated)", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <Icon name="movie" size={32} style={{ opacity: 0.2 }} />
          </div>
        )}
        <span className="card-duration">{formatDuration(video.duration_seconds)}</span>
      </div>
      <div className="card-content">
        <h4 className="card-title" title={video.title}>{video.title}</h4>
        <div className="card-meta-row">
          <span className="program-badge autre">{video.program || t("library.noProgram")}</span>
          {video.release && <span className="release-badge">{t("library.releaseBadge", { release: video.release })}</span>}
        </div>
      </div>
    </div>
  );
}

function ProgramGroup({ program, items, selection, onOpen }: { program: string; items: Video[] } & Omit<Props, "videos">) {
  const { t } = useAppSettings();
  const gridRef = useRef<HTMLDivElement>(null);
  const view = useGridWindow(gridRef, items.length, ".video-card");
  const ids = items.map((v) => v.id);
  return (
    <div>
      <h3 style={{ fontSize: "0.85rem", marginBottom: "16px", color: "var(--accent-text)" }}>
        <label style={{ display: "inline-flex", alignItems: "center", gap: "8px", cursor: "pointer" }} title={t("library.selectGroupTitle")}>
          <input
            type="checkbox"
            checked={selection.allSelected(ids)}
            onChange={(e) => selection.setMany(ids, e.target.checked)}
            style={{ width: "16px", height: "16px", cursor: "pointer" }}
          />
          <span>
            {program === "" ? t("library.noProgram") : program}{" "}
            <span style={{ color: "var(--text-dim)" }}>({items.length})</span>
          </span>
        </label>
      </h3>
      <div className="videos-grid" ref={gridRef}>
        {view.before > 0 && <div aria-hidden="true" style={{ gridColumn: "1 / -1", height: view.before }} />}
        {items.slice(view.start, view.end).map((video) => (
          <VideoCard
            key={video.id}
            video={video}
            selected={selection.selectedIds.has(video.id)}
            onToggle={() => selection.toggle(video.id)}
            onOpen={() => onOpen(video)}
          />
        ))}
        {view.after > 0 && <div aria-hidden="true" style={{ gridColumn: "1 / -1", height: view.after }} />}
      </div>
    </div>
  );
}

export default function VideoGrid({ videos, selection, onOpen }: Props) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "32px" }}>
      {programGroups(videos).map((group) => (
        <ProgramGroup key={group.program} program={group.program} items={group.items} selection={selection} onOpen={onOpen} />
      ))}
    </div>
  );
}
