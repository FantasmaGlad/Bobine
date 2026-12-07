"use client";
import React from "react";
import AppLogo from "@/components/AppLogo";
import Icon from "@/components/Icon";
import { getApiUrl } from "@/lib/api/apiUrl";
import { formatTime, formatWallClock } from "@/lib/ui/format";
import { useInterpolatedPosition, type PositionFeed } from "@/lib/playback/useInterpolatedPosition";
import type { RadioState } from "@/lib/radio/useRadioSocket";
import { useServerClock } from "@/lib/server/useServerClock";
import type { SendRadio } from "@/lib/playback/sendCommand";

function RadioClock() {
  return <span className="radio-screen-clock">{formatWallClock(useServerClock())}</span>;
}

function RadioProgress({ position, duration, sendCommand }: { position: PositionFeed; duration: number; sendCommand: NowPlayingProps["sendCommand"] }) {
  const livePosition = useInterpolatedPosition(position);
  return (
    <div className="radio-screen-progress">
      <span>{formatTime(livePosition)}</span>
      <input
        type="range"
        min={0}
        max={duration || 0}
        step={1}
        value={livePosition}
        onChange={(e) => sendCommand("radio_seek", { position_seconds: Number(e.target.value) })}
        className="seek-slider"
        style={{ flex: 1 }}
      />
      <span>{formatTime(duration)}</span>
    </div>
  );
}

interface NowPlayingProps {
  t: (key: string, vars?: Record<string, string | number>) => string;
  state: RadioState;
  connected: boolean;
  position: PositionFeed;
  sendCommand: SendRadio;
  handlePlayPause: () => void;
}

export default function NowPlaying({ t, state, connected, position, sendCommand, handlePlayPause }: NowPlayingProps) {
  const currentTrack = state.current_track;
  const coverSrc = currentTrack?.cover_url ? getApiUrl(currentTrack.cover_url) : null;
  const duration = state.duration_seconds ?? currentTrack?.duration_seconds ?? 0;
  return (
    <>
      {!currentTrack ? (
        <>
          <AppLogo className="radio-brand-logo" />
          <RadioClock />
          <span className="radio-screen-idle-label">
            {connected ? t("radioScreen.idleHint") : t("radioRemote.disconnected")}
          </span>
        </>
      ) : (
        <>
          <div className="radio-cover">
            {coverSrc ? <img src={coverSrc} alt="" /> : <Icon name="music_note" size={64} />}
          </div>

          <div>
            <div className="radio-meta-title">{currentTrack.title}</div>
            <div className="radio-meta-artist">
              {currentTrack.artist || t("radioLibrary.unknownArtist")}
              {currentTrack.album ? ` — ${currentTrack.album}` : ""}
            </div>
          </div>

          <RadioProgress position={position} duration={duration} sendCommand={sendCommand} />

          <div className="radio-screen-controls">
            <button className="radio-transport-btn" onClick={() => sendCommand("radio_previous_track")} title={t("radioRemote.previousTrack")}>
              <Icon name="skip_previous" size={22} filled />
            </button>
            <button aria-label={state.playing ? t("common.pause") : t("common.play")} className="radio-transport-btn main" onClick={handlePlayPause}>
              <Icon name={state.playing ? "pause" : "play_arrow"} size={30} filled />
            </button>
            <button className="radio-transport-btn" onClick={() => sendCommand("radio_next_track")} title={t("radioRemote.nextTrack")}>
              <Icon name="skip_next" size={22} filled />
            </button>
          </div>

          <div className="radio-screen-volume">
            <Icon name="volume_up" size={18} />
            <input
              type="range"
              min={0}
              max={100}
              step={1}
              value={state.volume}
              onChange={(e) => sendCommand("volume", { volume: Number(e.target.value) })}
              className="volume-slider"
              style={{ flex: 1 }}
            />
            <span>{state.volume}%</span>
          </div>
        </>
      )}
    </>
  );
}
