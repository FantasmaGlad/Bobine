"use client";

import React, { useEffect } from "react";
import { useRouter } from "next/navigation";
import { usePlaybackSocket } from "@/lib/playback/usePlaybackSocket";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { useHoverSound } from "@/lib/effects/useHoverSound";
import { useThemeAccentForeground } from "@/lib/settings/useThemeAccentForeground";
import { useKioskRemote } from "@/lib/input/useKioskRemote";
import { useCinemaVideos, useFeatured, useProgramRows } from "@/components/cinema/useCinemaVideos";
import AppLogo from "@/components/AppLogo";
import { formatWallClock } from "@/lib/ui/format";
import GridCatalogue from "@/components/grid/GridCatalogue";
import GridRadioActive from "@/components/grid/GridRadioActive";
import GridStandby from "@/components/grid/GridStandby";
import GridHero from "@/components/grid/GridHero";
import { gridRemoteKeys } from "@/components/grid/gridRemoteKeys";
import { useGridLaunch, useWallClock } from "@/components/grid/useGridLaunch";
import { useNowPlaying } from "@/components/cinema/useNowPlaying";
import { useRatingPrompt } from "@/components/grid/useRatingPrompt";
import { WIRED_OUTPUT } from "@/lib/outputs/outputs";

export default function GridPage() {
  const { t, wiredDisplayMode, setWiredDisplayMode, waitTimeBetweenCourses } = useAppSettings();
  const now = useWallClock();
  const router = useRouter();

  const { state, sendCommand, displayOutputs, cinemaState, libraryVersion } = usePlaybackSocket(undefined, undefined, WIRED_OUTPUT, undefined, "grid");
  const displayOutputCable = displayOutputs[WIRED_OUTPUT] ?? null;

  useEffect(() => {
    if (state.state === "coach_mode") {
      router.replace("/coach");
    }
  }, [state.state, router]);
  const playHoverSound = useHoverSound("/sounds/survole.mp3");
  const themeFg = useThemeAccentForeground();
  const videos = useCinemaVideos(libraryVersion);
  const { launchWarning, handleSelect } = useGridLaunch(sendCommand, displayOutputCable, t("cinema.gridNoScreen"));

  const {
    nowPlaying, playPause: handleNowPlayingPlayPause, seekDelta: handleNowPlayingSeekDelta, commitSeek, stop: handleNowPlayingStop,
  } = useNowPlaying(cinemaState, sendCommand, true);

  const [ratingCourse, setRatingCourse] = useRatingPrompt(nowPlaying);

  const featured = useFeatured(videos);

  const rows = useProgramRows(videos, t("cinema.otherProgram"));

  useKioskRemote(() => gridRemoteKeys({
    headless: wiredDisplayMode === "headless",
    playing: Boolean(nowPlaying),
    playPause: handleNowPlayingPlayPause,
    seekDelta: handleNowPlayingSeekDelta,
    stop: handleNowPlayingStop,
  }));

  if (wiredDisplayMode === "headless") {
    return <GridStandby t={t} now={now} nowPlaying={nowPlaying} themeFg={themeFg} onSwitchToDual={() => setWiredDisplayMode("dual_screen")} />;
  }

  if (displayOutputCable === "radio") {
    return <GridRadioActive t={t} now={now} />;
  }

  return (
    <div className="cinema-root">
      {launchWarning && <div className="grid-launch-warning">{launchWarning}</div>}
      {videos.length === 0 && (
        <div className="cinema-empty-screen">
          <AppLogo className="cinema-empty-logo" />
          <span className="cinema-empty-clock">{formatWallClock(now)}</span>
          <span className="cinema-empty-message">{t("cinema.empty")}</span>
        </div>
      )}

      <div className="cinema-layer cinema-grid-layer visible">
        {featured && (
          <GridHero t={t} featured={featured} onSelect={handleSelect} ratingCourse={ratingCourse} onCloseRating={() => setRatingCourse(null)}
            autoCloseSeconds={waitTimeBetweenCourses > 0 ? waitTimeBetweenCourses : 20} nowPlaying={nowPlaying} stop={handleNowPlayingStop}
            playPause={handleNowPlayingPlayPause} seekDelta={handleNowPlayingSeekDelta} commitSeek={commitSeek} />
        )}

        <GridCatalogue t={t} videos={videos} rows={rows} handleSelect={handleSelect} playHoverSound={playHoverSound} />
      </div>
    </div>
  );
}
