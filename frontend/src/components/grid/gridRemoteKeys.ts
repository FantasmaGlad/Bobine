import { activateDomFocus, moveDomFocus, moveDomFocus2D } from "@/lib/input/focusNavigation";

const STANDBY_ACTIONS = ".grid-standby-actions button, .grid-standby-actions a";
const CATALOGUE_ITEMS = ".cinema-card, .cinema-hero-play";
const SEEK_STEP_S = 30;

interface GridRemote {
  headless: boolean;
  playing: boolean;
  playPause: () => void;
  seekDelta: (delta: number) => void;
  stop: () => void;
}

export function gridRemoteKeys({ headless, playing, playPause, seekDelta, stop }: GridRemote) {
  if (headless) {
    return {
      onLeft: () => moveDomFocus(STANDBY_ACTIONS, -1),
      onRight: () => moveDomFocus(STANDBY_ACTIONS, 1),
      onUp: () => moveDomFocus(STANDBY_ACTIONS, -1),
      onDown: () => moveDomFocus(STANDBY_ACTIONS, 1),
      onEnter: () => activateDomFocus(STANDBY_ACTIONS),
      onPlayPause: playPause,
    };
  }
  return {
    onLeft: () => moveDomFocus2D(CATALOGUE_ITEMS, "left"),
    onRight: () => moveDomFocus2D(CATALOGUE_ITEMS, "right"),
    onUp: () => moveDomFocus2D(CATALOGUE_ITEMS, "up"),
    onDown: () => moveDomFocus2D(CATALOGUE_ITEMS, "down"),
    onPrev: () => (playing ? seekDelta(-SEEK_STEP_S) : moveDomFocus2D(CATALOGUE_ITEMS, "left")),
    onNext: () => (playing ? seekDelta(SEEK_STEP_S) : moveDomFocus2D(CATALOGUE_ITEMS, "right")),
    onEnter: () => activateDomFocus(CATALOGUE_ITEMS),
    onPlayPause: () => {
      if (playing) {
        playPause();
      } else {
        activateDomFocus(CATALOGUE_ITEMS);
      }
    },
    onBack: () => {
      if (playing) {
        stop();
      }
    },
  };
}
