"use client";

import React, { useState } from "react";
import type { CinemaRemoteState, PlaybackState } from "@/lib/playback/usePlaybackSocket";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import type { PositionFeed } from "@/lib/playback/useInterpolatedPosition";
import { useVideoChapters } from "@/lib/media/chapters";
import type { DisplayOutput, DisplayOutputs } from "@/lib/outputs/displayChannel";
import KioskControls from "@/components/mobile-remote/KioskControls";
import { OutputSwitches, RemoteMain } from "@/components/mobile-remote/RemoteMain";
import SignagePanel from "@/components/dashboard/SignagePanel";
import LaunchSheet, { type BackgroundSummary, type PlaylistSummary, type VideoSummary } from "@/components/dashboard/LaunchSheet";
import { DEFAULT_OUTPUT, hasMode, outputById, type OutputId } from "@/lib/outputs/outputs";
import type { SendPlayback } from "@/lib/playback/sendCommand";

interface MobileRemoteProps {
  state: PlaybackState;
  position: PositionFeed;
  connected: boolean;
  sendCommand: SendPlayback;
  videos: VideoSummary[];
  playlists: PlaylistSummary[];
  backgrounds: BackgroundSummary[];
  getApiUrl: (path: string) => string;
  displayOutputs: DisplayOutputs;
  cinemaLive: CinemaRemoteState | null;
  onCinemaPlayPause: () => void;
  onSetDisplayOutput: (channel: OutputId, output: DisplayOutput) => void;
  channel?: OutputId;
}

export default function MobileRemote({
  state,
  position,
  connected,
  sendCommand,
  videos,
  playlists,
  backgrounds,
  getApiUrl,
  displayOutputs,
  cinemaLive,
  onCinemaPlayPause,
  onSetDisplayOutput,
  channel,
}: MobileRemoteProps) {
  const { t } = useAppSettings();
  const [sheet, setSheet] = useState<"none" | "launch">("none");

  const current = channel ?? DEFAULT_OUTPUT;
  const channelOutput = displayOutputs[current] ?? null;
  const channelCinema = channelOutput === "cinema";
  const channelSignage = channelOutput === "signage";
  const radioChannel = hasMode(current, "radio") && channelOutput === "radio" ? outputById(current).radioChannel : null;
  const channelRadio = radioChannel !== null;

  if ((channelCinema || channelRadio || channelSignage) && sheet !== "none") setSheet("none");

  const isActive = state.current_video !== null || state.state === "playlist_waiting" || state.state === "background";
  const kioskChapters = useVideoChapters(state.current_video?.id, getApiUrl);
  const cinemaChapters = useVideoChapters(cinemaLive?.video_id, getApiUrl);

  const main = connected && channelSignage ? <SignagePanel channel={current} /> : (
    <RemoteMain
      connected={connected} radioChannel={radioChannel} channelCinema={channelCinema} isActive={isActive}
      cinemaLive={cinemaLive} cinemaChapters={cinemaChapters} kioskChapters={kioskChapters} state={state} position={position}
      videos={videos} getApiUrl={getApiUrl} sendCommand={sendCommand} onCinemaPlayPause={onCinemaPlayPause} onLaunch={() => setSheet("launch")} t={t}
    />
  );

  return (
    <div className="mobile-remote">
      {connected && (
        <OutputSwitches channel={channel} displayOutputs={displayOutputs} onSetDisplayOutput={onSetDisplayOutput} t={t} />
      )}
      {main}
      {!channelCinema && !channelSignage && (
        <KioskControls state={state} isActive={isActive} channel={channel} sendCommand={sendCommand} onLaunch={() => setSheet("launch")} />
      )}
      <LaunchSheet
        t={t} open={sheet !== "none"} onClose={() => setSheet("none")}
        videos={videos} playlists={playlists} backgrounds={backgrounds} sendCommand={sendCommand}
      />
    </div>
  );
}
