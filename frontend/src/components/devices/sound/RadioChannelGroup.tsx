"use client";

import Icon from "@/components/Icon";
import ResponsiveSelect from "@/components/ResponsiveSelect";
import type { SelectOption } from "@/components/select/options";
import { summarizeRouting, type RoutingRoute } from "@/lib/devices/routing";
import type { RadioChannelId } from "@/lib/outputs/outputs";
import { hasSolo } from "@/lib/radio/radioMix";
import type { RadioFeed } from "@/lib/radio/radioFeedState";
import type { useRadioMixer } from "../mixer/useRadioMixer";
import type { useRoutingModel, RoutingSave } from "../routing/useRouting";
import type { SectionProps } from "../shared/section";
import SoundRow from "./SoundRow";

function OutputCell({ channel, route, options, saver, disabled, t }: {
  channel: RadioChannelId; route: RoutingRoute | null; options: SelectOption[]; saver: RoutingSave; disabled: boolean; t: SectionProps["t"];
}) {
  return (
    <div className="sd-output-cell">
      <ResponsiveSelect value={route?.sink_id ?? ""} placeholder={t("devices.routing.defaultOutput")} options={options} disabled={disabled}
        title={t("devices.routing.output")} onChange={(value) => void saver.assign({ channel, sinkId: value || null })} />
      {route && (
        <label className="sd-fallback">
          <input type="checkbox" checked={route.fallback === "mute"} disabled={disabled}
            onChange={(e) => void saver.save({ channel, fallback: e.target.checked ? "mute" : "default" }, t("devices.routing.saved"))} />
          {t("devices.routing.muteWhenUnplugged")}
        </label>
      )}
    </div>
  );
}

const WARNING_TONES = new Set(["warn", "bad"]);

interface Props {
  channel: RadioChannelId;
  mixer: ReturnType<typeof useRadioMixer>;
  feed: RadioFeed;
  outputs: ReturnType<typeof useRoutingModel>["outputs"];
  routable: boolean;
  options: SelectOption[];
  saver: RoutingSave;
  caps: SectionProps["caps"];
  t: SectionProps["t"];
}

export default function RadioChannelGroup({ channel, mixer, feed, outputs, routable, options, saver, caps, t }: Props) {
  const { mix, sound, playing } = mixer.current(channel);
  const levels = playing ? feed.levels[channel] : undefined;
  const output = outputs.find((o) => o.channel === channel);
  const route = output?.route ?? null;
  const summary = output ? summarizeRouting(output) : null;
  const name = t(`outputs.${channel}`);
  return (
    <section className="sd-group" aria-label={name}>
      {hasSolo(mix) && (
        <p className="dv-note">
          <Icon name="info" size={16} /><span>{t("devices.mixer.soloActive")}</span>
          <button type="button" className="btn btn-secondary" onClick={() => mixer.patchMix(channel, { music: { solo: false }, announcements: { solo: false } })}>
            {t("devices.mixer.soloClear")}
          </button>
        </p>
      )}
      <SoundRow icon="radio" title={name} t={t}
        sub={playing ? feed.channels[channel]?.title ?? t("devices.routing.playing") : t("devices.routing.stopped")}
        output={routable
          ? <OutputCell channel={channel} route={route} options={options} saver={saver} disabled={saver.busy || !caps.audio_list?.supported} t={t} />
          : <span className="dv-sub">{t("devices.routing.defaultOutput")}</span>}
        fader={{ gain: mix.master.gain_db, muted: mix.master.muted, level: levels?.master,
          onGain: (db) => mixer.patchMix(channel, { master: { gain_db: db } }),
          onMute: () => mixer.patchMix(channel, { master: { muted: !mix.master.muted } }) }}
        sound={sound} onSound={(next) => mixer.patchSound(channel, next)} />
      {summary && WARNING_TONES.has(summary.tone) && (
        <p className="dv-note dv-note--strong" role="status">
          <Icon name="warning" size={16} />
          <span>{t(`devices.routing.status.${summary.key}`, { name: route?.label ?? "", app: output?.server?.app ?? "" })}</span>
        </p>
      )}
      <SoundRow icon="campaign" title={t("devices.mixer.strips.announcements")} nested t={t}
        fader={{ gain: mix.announcements.gain_db, muted: mix.announcements.muted, level: levels?.announcements,
          onGain: (db) => mixer.patchMix(channel, { announcements: { gain_db: db } }),
          onMute: () => mixer.patchMix(channel, { announcements: { muted: !mix.announcements.muted } }) }}
        sound={mix.announcements.sound} onSound={(next) => mixer.patchMix(channel, { announcements: { sound: next } })} />
    </section>
  );
}
