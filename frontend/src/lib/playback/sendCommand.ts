import type { PlaybackCommand, RadioCommand } from "./playbackCommands.generated.ts";

export type CommandParams = Record<string, unknown>;
export type SendPlayback = (command: PlaybackCommand, params?: CommandParams) => void;
export type SendRadio = (command: RadioCommand, params?: CommandParams) => void;
