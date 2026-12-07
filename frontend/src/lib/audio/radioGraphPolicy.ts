import type { RadioRoute } from "../outputs/audioRoute.ts";
import { isNeutralMix, type RadioMix } from "../radio/radioMix.ts";
import { isNeutralSound, type RadioSoundSettings } from "../radio/radioSound.ts";

export function needsWebAudioGraph(
  sound: RadioSoundSettings,
  mix: RadioMix,
  route: RadioRoute | null,
  meter: boolean,
): boolean {
  return !isNeutralSound(sound) || !isNeutralMix(mix) || route !== null || meter;
}
