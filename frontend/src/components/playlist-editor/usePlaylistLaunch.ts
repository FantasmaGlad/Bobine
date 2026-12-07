import { usePlaybackSocket } from "@/lib/playback/usePlaybackSocket";
import type { ShowToast } from "@/lib/ui/useToast";
import type { Translate } from "./types";
import type { PlaybackCommand } from "@/lib/playback/playbackCommands.generated";

export function usePlaylistLaunch(prefix: string, t: Translate, showToast: ShowToast, command: PlaybackCommand, param: string) {
  const { connected, sendCommand } = usePlaybackSocket();
  return (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    if (!connected) {
      showToast(t(`${prefix}.screenDisconnected`), "error");
      return;
    }
    sendCommand(command, { [param]: id });
    showToast(t(`${prefix}.launchedToast`));
  };
}
