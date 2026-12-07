"use client";

import React, { useState } from "react";
import Link from "next/link";
import Icon from "@/components/Icon";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import NowPlayingCard from "@/components/radio/remote/NowPlayingCard";
import PlaylistLauncher from "@/components/radio/remote/PlaylistLauncher";
import QueuePanel from "@/components/radio/remote/QueuePanel";
import { outputOfRadio, type RadioChannelId } from "@/lib/outputs/outputs";
import { RadioEvent, useRadioSocket } from "@/lib/radio/useRadioSocket";

interface RadioRemotePanelProps {
  channel: RadioChannelId;
  variant?: "full" | "compact";
}

export default function RadioRemotePanel({ channel, variant = "full" }: RadioRemotePanelProps) {
  const { t } = useAppSettings();
  const [lastCause, setLastCause] = useState("sync");
  const handleRadioEvent = (evt: RadioEvent) => setLastCause(evt.cause);
  const { state, connected, sendCommand } = useRadioSocket(handleRadioEvent, undefined, channel);
  const position = { seconds: state.position_seconds, playing: state.playing, cause: lastCause };

  return (
    <>
      <NowPlayingCard state={state} connected={connected} position={position} sendCommand={sendCommand} />
      <div className="dashboard-bento-grid" style={variant === "compact" ? { gridTemplateColumns: "1fr" } : undefined}>
        <div className="bento-col-main">
          <PlaylistLauncher sendCommand={sendCommand} />
          <Link href="/settings/?vue=sound" className="btn btn-secondary radio-sound-link">
            <Icon name="graphic_eq" size={18} />
            {t("radioRemote.soundSettings")}
          </Link>
        </div>
        {variant === "full" && (
          <div className="bento-col-side">
            <QueuePanel outputId={outputOfRadio(channel).id} state={state} sendCommand={sendCommand} />
          </div>
        )}
      </div>
    </>
  );
}
