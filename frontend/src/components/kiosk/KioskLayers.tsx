"use client";

import type { RefObject } from "react";
import { getApiUrl } from "@/lib/api/apiUrl";
import { subtitleSrc, type SubtitleTrack } from "@/lib/media/subtitles";
import type { PlaybackState } from "@/lib/playback/usePlaybackSocket";
import type { SendPlayback } from "@/lib/playback/sendCommand";

export function KioskVideoLayer({
  state,
  videoRef,
  subtitles,
  visible,
  onTimeUpdate,
  sendCommand,
}: {
  state: PlaybackState;
  videoRef: RefObject<HTMLVideoElement | null>;
  subtitles: SubtitleTrack[];
  visible: boolean;
  onTimeUpdate: () => void;
  sendCommand: SendPlayback;
}) {
  const toggle = () => sendCommand(state.state === "playing" ? "pause" : "play");
  return (
    <div
      className={`kiosk-layer kiosk-video-layer ${visible ? "visible" : ""}`}
      onClick={() => {
        if (visible && state.current_video) toggle();
      }}
    >
      <video
        ref={videoRef}
        className="kiosk-video"
        crossOrigin="anonymous"
        onTimeUpdate={onTimeUpdate}
        onEnded={() => sendCommand("video_ended", { video_id: state.current_video?.id })}
        onClick={(e) => {
          e.stopPropagation();
          if (state.current_video) toggle();
        }}
        preload="auto"
        playsInline
      >
        {subtitles.map((sub, i) => (
          <track
            key={sub.id}
            kind="subtitles"
            data-subtitle-id={sub.id}
            src={subtitleSrc(getApiUrl, sub.vtt_url)}
            srcLang={sub.language_code}
            label={sub.language_label}
            default={i === 0}
          />
        ))}
      </video>
    </div>
  );
}

export function KioskBackgroundLayers({
  bgVideoRef,
  active,
  isImage,
  backgroundId,
}: {
  bgVideoRef: RefObject<HTMLVideoElement | null>;
  active: boolean;
  isImage: boolean;
  backgroundId: number | null;
}) {
  return (
    <>
      <div className={`kiosk-layer kiosk-video-layer ${active && !isImage ? "visible" : ""}`}>
        <video ref={bgVideoRef} className="kiosk-video" loop muted playsInline autoPlay />
      </div>

      <div className={`kiosk-layer kiosk-video-layer ${active && isImage ? "visible" : ""}`}>
        {isImage && backgroundId !== null && (
          <img className="kiosk-video" src={getApiUrl(`/backgrounds/${backgroundId}/stream`)} alt="" />
        )}
      </div>
    </>
  );
}
