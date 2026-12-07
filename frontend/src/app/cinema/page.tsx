"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import CinemaGrid from "@/components/cinema/CinemaGrid";
import { EmptyScreen, StandbyScreen } from "@/components/cinema/CinemaScreens";
import CinemaVideoLayer from "@/components/cinema/CinemaVideoLayer";
import UpNextLayer from "@/components/cinema/UpNextLayer";
import { useCinemaDecks, useControlsVisibility, type Deck } from "@/components/cinema/useCinemaDecks";
import { useCinemaRemoteCommands, type CinemaCommand } from "@/components/cinema/useCinemaRemoteCommands";
import { useCinemaSession } from "@/components/cinema/useCinemaSession";
import { useCinemaTransport } from "@/components/cinema/useCinemaTransport";
import { useCinemaVideos } from "@/components/cinema/useCinemaVideos";
import { useNowPlaying } from "@/components/cinema/useNowPlaying";
import { useCinemaReport, useStallWatchdog } from "@/components/cinema/usePlaybackGuards";
import VolumeOsd from "@/components/VolumeOsd";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { getApiUrl } from "@/lib/api/apiUrl";
import { useVideoChapters } from "@/lib/media/chapters";
import { buildOutputUrl } from "@/lib/outputs/displayChannel";
import { useApplySubtitleMode, useVideoSubtitles } from "@/lib/media/subtitles";
import { getDisplayChannel, isWiredDisplay, useDisplayOutputRedirect } from "@/lib/outputs/useDisplayOutputRedirect";
import { useMediaSound } from "@/lib/player/useMediaSound";
import { useStoryboard } from "@/lib/player/useStoryboard";
import { usePlaybackSocket } from "@/lib/playback/usePlaybackSocket";
import { useVolumeHud } from "@/lib/player/volumeHud";
import type { OutputId } from "@/lib/outputs/outputs";

const CONTROLS_HIDE_MS = 3000;
const POSITION_REFRESH_MS = 1000;

export default function CinemaPage() {
  const { t, wiredDisplayMode } = useAppSettings();
  const [volumeHud, showVolumeHud] = useVolumeHud();
  const [activeSubtitle, setActiveSubtitle] = useState<number | "off">("off");
  const [channel] = useState<OutputId>(() => getDisplayChannel("cinema"));
  const lastPositionUpdate = useRef(0);
  const lastSeekRef = useRef(0);
  const cinemaCmdRef = useRef<CinemaCommand | null>(null);
  const { controlsVisible, wakeControls } = useControlsVisibility(CONTROLS_HIDE_MS);
  const decks = useCinemaDecks(wakeControls);
  const { deckA, deckB, videoRef, activeDeck, setIsPlaying } = decks;

  const hideControls = wiredDisplayMode === "dual_screen" && isWiredDisplay();
  const { state, displayOutputs, sendCommand, cinemaState, libraryVersion, serverNow } = usePlaybackSocket(
    undefined, undefined, channel, (action, positionSeconds, videoId, extra) => cinemaCmdRef.current?.(action, positionSeconds, videoId, extra), "cinema",
  );
  const videos = useCinemaVideos(libraryVersion);
  const session = useCinemaSession(videos, decks);
  const { phase, selected, position, setPosition, handleSelect, backToMenu, handleEnded } = session;
  const subtitles = useVideoSubtitles(selected?.id, getApiUrl);
  useApplySubtitleMode([deckA, deckB], subtitles, activeSubtitle);
  const chapters = useVideoChapters(selected?.id, getApiUrl);
  const storyboard = useStoryboard(selected?.id);
  const remote = useNowPlaying(cinemaState, sendCommand);
  useMediaSound(deckA, state.sound);
  useMediaSound(deckB, state.sound);
  useDisplayOutputRedirect("cinema", displayOutputs);

  const [subtitleFor, setSubtitleFor] = useState(selected?.id);
  if (subtitleFor !== selected?.id) {
    setSubtitleFor(selected?.id);
    setActiveSubtitle("off");
  }

  useEffect(() => {
    if (state.state === "coach_mode") window.location.replace(buildOutputUrl("kiosk", window.location.search, channel));
  }, [state.state, channel]);

  const { standby, seekDrag, setSeekDrag, scrubHud, playPause, seekTo } = useCinemaTransport({ decks, session, chapters, wakeControls, showVolumeHud });
  useCinemaRemoteCommands({ cinemaCmdRef, lastSeekRef, videos, decks, session, serverNow });
  useStallWatchdog(videoRef, lastSeekRef);
  const reportNow = useCinemaReport(phase === "playing", selected, videoRef, sendCommand);

  const playingLayer = phase === "playing";
  const reportPosition = useCallback((seconds: number) => {
    if (Date.now() - lastPositionUpdate.current < POSITION_REFRESH_MS) return;
    lastPositionUpdate.current = Date.now();
    setPosition(seconds);
  }, [setPosition]);

  const deckProps = (deck: Deck) => ({
    active: activeDeck === deck,
    subtitles,
    onClick: playPause,
    onEnded: handleEnded,
    onPosition: reportPosition,
    onPlaying: (playing: boolean) => {
      setIsPlaying(playing);
      reportNow.current?.();
    },
    onSeeked: (seconds: number) => {
      setPosition(seconds);
      reportNow.current?.();
    },
  });

  return (
    <div className="cinema-root" onMouseMove={playingLayer ? wakeControls : undefined} onTouchStart={playingLayer ? wakeControls : undefined} onPointerDown={playingLayer ? wakeControls : undefined}>
      {videos.length === 0 && <EmptyScreen />}
      {(hideControls || standby) && phase === "grid" && <StandbyScreen />}
      {!(hideControls || standby) && <CinemaGrid visible={phase === "grid"} videos={videos} remote={remote} onSelect={handleSelect} />}
      <CinemaVideoLayer t={t} decks={decks} deckProps={deckProps} playingLayer={playingLayer} selected={selected} shownPosition={seekDrag ?? position}
        duration={selected?.duration_seconds ?? 0} previewing={seekDrag !== null || scrubHud.visible} controlsVisible={controlsVisible} hideControls={hideControls}
        chapters={chapters} storyboard={storyboard} subtitles={subtitles} activeSubtitle={activeSubtitle} onSubtitle={setActiveSubtitle}
        playPause={playPause} backToMenu={backToMenu} onDrag={setSeekDrag} onSeek={seekTo} />
      <UpNextLayer visible={phase === "ended"} ended={session.endedVideo} upNext={session.upNext} remaining={session.upNextRemaining} onPlay={handleSelect} onBack={backToMenu} onCloseRating={() => session.setEndedVideo(null)} />
      <VolumeOsd {...volumeHud} overVideo={phase !== "grid"} />
    </div>
  );
}
