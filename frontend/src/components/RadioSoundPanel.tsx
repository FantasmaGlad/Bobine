"use client";

import React from "react";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { knownPresetId, matchingPreset, type RadioSoundSettings } from "@/lib/radio/radioSound";
import { BandSliders, BassSlider, PresetChips, SoundToggles } from "./radio-sound/SoundControls";
import { useSoundDraft } from "./radio-sound/useSoundDraft";
import type { SendRadio } from "@/lib/playback/sendCommand";

interface RadioSoundPanelProps {
  sound: RadioSoundSettings;
  sendCommand: SendRadio;
}

export default function RadioSoundPanel({ sound, sendCommand }: RadioSoundPanelProps) {
  const { t } = useAppSettings();
  const { current, commit, setManual } = useSoundDraft(sound, sendCommand);
  const activePreset = knownPresetId(current.preset) ?? matchingPreset(current);
  const controls = { current, commit, setManual, t };

  return (
    <div className="radio-sound-panel">
      <div className="radio-sound-head">
        <span className="radio-sound-title">{t("radioSound.title")}</span>
        <label className="radio-sound-switch" title={t("radioSound.enabledHint")}>
          <input type="checkbox" checked={current.enabled} onChange={(e) => commit({ ...current, enabled: e.target.checked })} />
          <span>{current.enabled ? t("radioSound.enabledOn") : t("radioSound.enabledOff")}</span>
        </label>
      </div>
      <PresetChips {...controls} activePreset={activePreset} />
      <BandSliders {...controls} />
      <BassSlider {...controls} />
      <SoundToggles {...controls} />
    </div>
  );
}
