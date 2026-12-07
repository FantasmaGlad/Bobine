"use client";
import React, { useState } from "react";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import CardBadge from "./CardBadge";
import CardFooter from "./CardFooter";
import CardPreview from "./CardPreview";
import type { BackgroundItem } from "./types";
import { outputIcon, type OutputPlayback } from "./useOutputPlayback";

export default function BackgroundCard({
  bg,
  isDefault,
  activeOutputs,
  onClick,
  onDelete,
}: {
  bg: BackgroundItem;
  isDefault: boolean;
  activeOutputs: OutputPlayback[];
  onClick: () => void;
  onDelete: () => void;
}) {
  const { t } = useAppSettings();
  const [hovering, setHovering] = useState(false);

  return (
    <div
      className={`video-card olc-press ${activeOutputs.length > 0 ? "program-rpm" : ""}`}
      onMouseEnter={() => setHovering(true)}
      onMouseLeave={() => setHovering(false)}
      onClick={onClick}
      style={{ cursor: "pointer", position: "relative" }}
    >
      <div className="thumbnail-wrapper" style={{ position: "relative", aspectRatio: "16/9", overflow: "hidden", borderRadius: "10px" }}>
        <CardPreview bg={bg} hovering={hovering} />

        <div style={{ position: "absolute", top: 8, left: 8, display: "flex", flexDirection: "column", gap: "6px", zIndex: 3 }}>
          {isDefault && (
            <CardBadge icon="bookmark" filled label={t("backgrounds.defaultBadge")} background="var(--accent-primary)" color="var(--accent-primary-fg)" />
          )}
        </div>

        <div style={{ position: "absolute", top: 8, right: 8, display: "flex", flexDirection: "column", gap: "6px", alignItems: "flex-end", zIndex: 3 }}>
          {activeOutputs.map((output) => (
            <CardBadge key={output.id} icon={outputIcon(output)} label={t("backgrounds.onOutput", { output: t(`outputs.${output.id}`) })}
              background={output.wired ? "var(--accent-success)" : "var(--accent-primary)"} color={output.wired ? "var(--ink)" : "var(--accent-primary-fg)"} />
          ))}
        </div>

        <span
          className="card-duration"
          style={{
            position: "absolute",
            bottom: 8,
            right: 8,
            background: "color-mix(in srgb, var(--ink) 75%, transparent)",
            color: "var(--specular)",
            padding: "2px 6px",
            borderRadius: "4px",
            fontSize: "0.72rem",
            fontWeight: 600,
          }}
        >
          {bg.duration_seconds ? `${Math.round(bg.duration_seconds)}s` : t("backgrounds.infiniteLoop")}
        </span>
      </div>

      <CardFooter bg={bg} onDelete={onDelete} />
    </div>
  );
}
