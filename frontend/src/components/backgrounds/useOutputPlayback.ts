import { usePlaybackSocket } from "@/lib/playback/usePlaybackSocket";
import { OUTPUTS, type OutputId } from "@/lib/outputs/outputs";

type Playback = ReturnType<typeof usePlaybackSocket>;

export interface OutputPlayback {
  id: OutputId;
  wired: boolean;
  state: Playback["state"];
  sendCommand: Playback["sendCommand"];
}

export function useOutputPlayback(): OutputPlayback[] {
  const sockets: Record<OutputId, Playback> = {
    cable: usePlaybackSocket(undefined, undefined, "cable"),
    network: usePlaybackSocket(undefined, undefined, "network"),
    network_2: usePlaybackSocket(undefined, undefined, "network_2"),
  };
  return OUTPUTS.map((output) => ({ id: output.id, wired: output.wired, state: sockets[output.id].state, sendCommand: sockets[output.id].sendCommand }));
}

export function outputIcon(output: OutputPlayback): string {
  return output.wired ? "cable" : "wifi";
}

export function showsBackground(output: OutputPlayback, backgroundId?: number): boolean {
  return output.state.state === "background" && (backgroundId === undefined || output.state.current_background?.id === backgroundId);
}
