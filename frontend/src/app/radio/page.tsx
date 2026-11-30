"use client";

import React, { useState } from "react";
import { useAppSettings } from "@/lib/AppSettingsContext";
import { useInterpolatedPosition } from "@/lib/useInterpolatedPosition";
import { useRadioSocket, type RadioEvent } from "@/lib/useRadioSocket";
import { radioChannelId } from "@/lib/displayChannel";
import UpcomingCourse from "@/components/UpcomingCourse";
import { UI_LANGUAGE } from "@/lib/i18n";
import { useNextCourse } from "@/lib/useNextCourse";
import { getDisplayChannel } from "@/lib/useDisplayOutputRedirect";
import Icon from "@/components/Icon";
import NowPlaying from "@/components/radio/NowPlaying";
import UnlockOverlay from "@/components/radio/UnlockOverlay";
import { useRadioRemote } from "@/components/radio/useRadioRemote";
import { useRadioDecks, useRadioPipeline, useRadioUnlock } from "@/components/radio/useRadioDecks";
import { applyRadioEvent, slotEnded, slotError, slotProgress } from "@/components/radio/engine/radioDecks";

export default function RadioScreenPage() {
  const { t } = useAppSettings();
  const radio = useRadioDecks();
  const { getDecks, audioARef, audioBRef, announcementAudioRef, unlocked } = radio;
  const [lastCause, setLastCause] = useState("sync");
  const handleEvent = (evt: RadioEvent) => {
    setLastCause(evt.cause);
    applyRadioEvent(getDecks(), evt);
  };

  const [displayChannel] = useState(() => getDisplayChannel("radio"));
  const radioChannel = radioChannelId(displayChannel);
  const nextCourse = useNextCourse(displayChannel, 60000);
  const socket = useRadioSocket(
    handleEvent,
    "kiosk",
    radioChannel,
  );
  const { state, connected, sendCommand } = socket;
  useRadioPipeline(radio, socket);
  const livePosition = useInterpolatedPosition(state.position_seconds, state.playing, lastCause);

  const { handleUnlock, autoplayProbed } = useRadioUnlock(radio, state);

  const currentTrack = state.current_track;

  const handlePlayPause = () => sendCommand(state.playing ? "pause" : "play");

  useRadioRemote({ unlocked, hasTrack: Boolean(currentTrack), volume: state.volume, handleUnlock, handlePlayPause, sendCommand });

  return (
    <div className="radio-screen">
      <audio ref={audioARef} onTimeUpdate={() => slotProgress(getDecks(), 0, state, sendCommand)} onEnded={() => slotEnded(getDecks(), 0, sendCommand)} onError={() => slotError(getDecks(), 0, state.volume, sendCommand)} />
      <audio ref={audioBRef} onTimeUpdate={() => slotProgress(getDecks(), 1, state, sendCommand)} onEnded={() => slotEnded(getDecks(), 1, sendCommand)} onError={() => slotError(getDecks(), 1, state.volume, sendCommand)} />
      <audio ref={announcementAudioRef} onEnded={() => sendCommand("announcement_ended")} />

      {state.current_announcement && (
        <div className="radio-announcement-banner">
          <Icon name="campaign" size={18} />
          {state.current_announcement.description}
        </div>
      )}

      {autoplayProbed && !unlocked && <UnlockOverlay t={t} onUnlock={handleUnlock} />}

      <NowPlaying
        t={t} state={state} connected={connected} livePosition={livePosition}
        sendCommand={sendCommand} handlePlayPause={handlePlayPause}
      />

      {nextCourse && (
        <div className="radio-next-course">
          <UpcomingCourse occurrence={nextCourse} variant="compact" label={t("kiosk.nextCourseLabel")}
            fallbackTitle={t("kiosk.scheduledCourseFallback")}
            when={new Date(nextCourse.run_at).toLocaleString(UI_LANGUAGE === "fr" ? "fr-FR" : "en-US", { weekday: "short", hour: "2-digit", minute: "2-digit" })} />
        </div>
      )}
    </div>
  );
}
