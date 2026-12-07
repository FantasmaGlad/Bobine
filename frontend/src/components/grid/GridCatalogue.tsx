"use client";

import CinemaAllList from "@/components/cinema/CinemaAllList";
import CinemaRow from "@/components/cinema/CinemaRow";
import type { useAppSettings } from "@/lib/settings/AppSettingsContext";
import type { CinemaVideo } from "@/lib/media/cinemaCatalog";

interface Props {
  t: ReturnType<typeof useAppSettings>["t"];
  videos: CinemaVideo[];
  rows: [string, CinemaVideo[]][];
  handleSelect: (video: CinemaVideo) => void;
  playHoverSound: () => void;
}

export default function GridCatalogue({ t, videos, rows, handleSelect, playHoverSound }: Props) {
  return (
    <div className="cinema-sections">
      {rows.length === 0 && videos.length > 0 && <p className="cinema-empty">{t("cinema.empty")}</p>}

      {rows.map(([programName, items], rowIndex) => (
        <CinemaRow
          key={programName}
          programName={programName}
          items={items}
          rowIndex={rowIndex}
          onSelect={handleSelect}
          onHover={playHoverSound}
          coursesCountLabel={t("cinema.coursesCount", { count: items.length })}
        />
      ))}

      {videos.length > 0 && (
        <section className="cinema-all">
          <h2>{t("cinema.allCourses")}</h2>
          <CinemaAllList videos={videos} onSelect={handleSelect} onHover={playHoverSound} />
        </section>
      )}
    </div>
  );
}
