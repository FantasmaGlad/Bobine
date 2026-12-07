"use client";

import React, { useState } from "react";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { getDisplayChannel } from "@/lib/outputs/useDisplayOutputRedirect";
import Icon from "@/components/Icon";
import { chapterToastPlacement } from "@/lib/media/chapters";
import SeekOsd, { useSeekHud } from "@/components/SeekOsd";
import ChapterToast from "@/components/ChapterToast";
import VolumeOsd from "@/components/VolumeOsd";
import { useVolumeHud } from "@/lib/player/volumeHud";
import CoachStage from "@/components/kiosk/CoachStage";
import PauseScreen from "@/components/PauseScreen";
import { thumbnailUrl } from "@/lib/media/thumbnail";
import WaitingLayers from "@/components/kiosk/WaitingLayers";
import { KioskBackgroundLayers, KioskVideoLayer } from "@/components/kiosk/KioskLayers";
import { useKioskMedia, useKioskOsd } from "@/components/kiosk/useKioskMedia";
import { useKioskPlayback } from "@/components/kiosk/useKioskPlayback";
import type { OutputId } from "@/lib/outputs/outputs";

const PROGRAM_ACCENT = "var(--accent-primary)";

export default function KioskPage() {
  const { t } = useAppSettings();
  const [channel] = useState<OutputId>(() => getDisplayChannel("kiosk"));
  const media = useKioskMedia(channel);
  const { videoRef, bgVideoRef, audioRef, needsAudioUnlock, unlockAudio } = media;
  const [osd, showOsd] = useKioskOsd();
  const [volumeHud, showVolumeHud] = useVolumeHud();
  const [seekHud, showSeekHud] = useSeekHud();
  const { state, sendCommand, subtitles, chapters, storyboard, handleTimeUpdate, handleAudioTimeUpdate } = useKioskPlayback({
    channel, media, showOsd, showVolumeHud, showSeekHud,
  });

  const isVideoLayer = state.state === "playing" || state.state === "paused";
  const isPaused = state.state === "paused";
  const isCoachMode = state.state === "coach_mode";
  const coachBackgroundId = state.current_background?.id ?? state.current_audio_course?.background_id ?? null;
  const backgroundIsImage = state.current_background?.is_image ?? false;
  const backgroundLayerActive = state.state === "background" || (isCoachMode && coachBackgroundId !== null);

  return (
    <div className="kiosk-root">
      <WaitingLayers t={t} state={state} channel={channel} />

      <KioskVideoLayer state={state} videoRef={videoRef} subtitles={subtitles} visible={isVideoLayer} onTimeUpdate={handleTimeUpdate} sendCommand={sendCommand} />

      {state.current_video && <SeekOsd {...seekHud} visible={seekHud.visible} chapters={chapters} board={storyboard} />}

      {state.state === "playing" && <ChapterToast chapters={chapters} videoRef={videoRef} label={t("chapters.toastLabel")} placement={chapterToastPlacement({ previewing: seekHud.visible, controlsVisible: false })} />}

      <KioskBackgroundLayers bgVideoRef={bgVideoRef} active={backgroundLayerActive} isImage={backgroundIsImage} backgroundId={coachBackgroundId} />

      <div
        className={`kiosk-layer kiosk-coach-mode ${isCoachMode ? "visible" : ""} ${
          coachBackgroundId !== null ? "with-background" : ""
        }`}
      >
        <audio
          ref={audioRef}
          onTimeUpdate={handleAudioTimeUpdate}
          onEnded={() => sendCommand("audio_track_ended", { track_index: state.audio_track_index })}
        />
        <CoachStage t={t} state={state} programAccent={PROGRAM_ACCENT} />
      </div>

      {isPaused && (
        <PauseScreen t={t} media={state.current_video ?? state.current_audio_course} kicker={t("kiosk.pausedLabel")} accent={PROGRAM_ACCENT}
          thumbnail={thumbnailUrl(state.current_video?.thumbnail_url || state.current_video?.thumbnail_path)}
          position={state.current_video ? state.position_seconds : state.audio_position_seconds ?? 0}
          duration={state.current_video?.duration_seconds ?? 0} resumeLabel={t("kiosk.resume")} onResume={() => sendCommand("play")} />
      )}

      {osd && (
        <div className="kiosk-osd">
          <Icon name={osd.icon} size={28} filled />
          <span className="kiosk-osd-label">{osd.label}</span>
        </div>
      )}

      {needsAudioUnlock && (
        <button className="kiosk-unlock-audio" onClick={unlockAudio}>
          <Icon name="volume_off" size={22} />
          {t("kiosk.unlockAudioLabel")}
        </button>
      )}

      <VolumeOsd {...volumeHud} overVideo={Boolean(state.current_video)} />
    </div>
  );
}
