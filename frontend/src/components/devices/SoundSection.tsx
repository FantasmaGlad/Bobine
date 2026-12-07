"use client";

import type { SelectOption } from "@/components/select/options";
import { audioDisplayName } from "@/lib/devices/audio";
import { summarizeRouting } from "@/lib/devices/routing";
import { OUTPUT_IDS, RADIO_CHANNELS } from "@/lib/outputs/outputs";
import type { RadioFeed } from "@/lib/radio/radioFeedState";
import { useRadioMixer } from "./mixer/useRadioMixer";
import { UnlockLabelsNote } from "./routing/RoutingNotes";
import { useRoutingModel, useRoutingSave } from "./routing/useRouting";
import { errorText, type SectionProps } from "./shared/section";
import RadioChannelGroup from "./sound/RadioChannelGroup";
import SoundRow from "./sound/SoundRow";
import { useVideoSound } from "./sound/useVideoSound";

type Props = SectionProps & { feed: RadioFeed };

export default function SoundSection({ caps, refreshKey, notify, t, feed }: Props) {
  const { routing, devices, outputs } = useRoutingModel(refreshKey);
  const saver = useRoutingSave(notify, t, routing.reload);
  const mixer = useRadioMixer(refreshKey, feed, notify, t);
  const video = useVideoSound(refreshKey, notify, t);

  if (mixer.stored.error) return <div className="rl-center-note">{errorText(mixer.stored.error, t)}</div>;

  const routable = !!routing.data?.supported;
  const options: SelectOption[] = devices.filter((d) => d.available && !d.hidden)
    .map((d) => ({ value: d.id, label: audioDisplayName(d), sublabel: t(`devices.audio.kind.${d.kind}`) }));
  const needsLabels = outputs.some((o) => summarizeRouting(o).key === "needsLabels");

  return (
    <div className="dv-section sd-table" role="table" aria-label={t("settingsPage.cat.sound.label")}>
      {RADIO_CHANNELS.map((channel) => (
        <RadioChannelGroup key={channel} channel={channel} mixer={mixer} feed={feed} outputs={outputs} routable={routable} options={options} saver={saver} caps={caps} t={t} />
      ))}
      <section className="sd-group" aria-label={t("devices.videoSound.title")}>
        {OUTPUT_IDS.map((channel) => (
          <SoundRow key={channel} icon="movie" title={t("devices.sound.videoOf", { output: t(`outputs.${channel}`) })} t={t}
            sound={video.sounds[channel]} onSound={(next) => video.save(channel, next)} />
        ))}
      </section>
      {needsLabels && <UnlockLabelsNote notify={notify} t={t} />}
    </div>
  );
}
