"use client";

import type { ComponentProps } from "react";
import ChapterToast from "@/components/ChapterToast";
import CinemaControls from "@/components/cinema/CinemaControls";
import CinemaDeck from "@/components/cinema/CinemaDeck";
import Icon from "@/components/Icon";
import PauseScreen from "@/components/PauseScreen";
import type { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { chapterToastPlacement, type Chapter } from "@/lib/media/chapters";
import { thumbnailUrl, type CinemaVideo } from "@/lib/media/cinemaCatalog";
import type { Storyboard } from "@/lib/player/storyboard";
import type { SubtitleTrack } from "@/lib/media/subtitles";
import type { Deck, useCinemaDecks } from "./useCinemaDecks";

interface Props {
  t: ReturnType<typeof useAppSettings>["t"];
  decks: ReturnType<typeof useCinemaDecks>;
  deckProps: (deck: Deck) => Omit<ComponentProps<typeof CinemaDeck>, "deck" | "ref">;
  playingLayer: boolean;
  selected: CinemaVideo | null;
  shownPosition: number;
  duration: number;
  previewing: boolean;
  controlsVisible: boolean;
  hideControls: boolean;
  chapters: Chapter[];
  storyboard: Storyboard | null;
  subtitles: SubtitleTrack[];
  activeSubtitle: number | "off";
  onSubtitle: (id: number | "off") => void;
  playPause: () => void;
  backToMenu: () => void;
  onDrag: (value: number) => void;
  onSeek: (value: number) => void;
}

export default function CinemaVideoLayer(props: Props) {
  const { t, decks, deckProps, playingLayer, selected, shownPosition, duration, previewing, controlsVisible, hideControls, chapters, playPause, backToMenu } = props;
  const { deckA, deckB, videoRef, isPlaying, needsTap } = decks;
  return (
    <div className={`cinema-layer cinema-video-layer ${playingLayer ? "visible" : ""}`} style={!playingLayer ? { display: "none", pointerEvents: "none" } : undefined}>
      <div className="cinema-deck-container">
        <CinemaDeck deck="a" ref={deckA} {...deckProps("A")} />
        <CinemaDeck deck="b" ref={deckB} {...deckProps("B")} />
      </div>
      {needsTap && (
        <button className="cinema-tap-to-play" onClick={playPause}>
          <Icon name="play_arrow" size={56} filled />
          <span>{t("cinema.play")}</span>
        </button>
      )}
      {playingLayer && !isPlaying && !needsTap && (
        <PauseScreen t={t} media={selected} thumbnail={selected ? thumbnailUrl(selected) : null} position={shownPosition} duration={duration}
          kicker={t("cinema.pause")} resumeLabel={t("cinema.play")} onResume={playPause} back={{ label: t("cinema.backToMenu"), onBack: backToMenu }} />
      )}
      {isPlaying && <ChapterToast chapters={chapters} videoRef={videoRef} label={t("chapters.toastLabel")} placement={chapterToastPlacement({ previewing, controlsVisible: !hideControls && playingLayer && controlsVisible })} />}
      {!hideControls && (
        <CinemaControls visible={playingLayer && (controlsVisible || !isPlaying)} playing={isPlaying} position={shownPosition} duration={duration} chapters={chapters}
          board={props.storyboard} scrubbing={previewing}
          subtitles={props.subtitles} activeSubtitle={props.activeSubtitle} onSubtitle={props.onSubtitle} onPlayPause={playPause} onBack={backToMenu} onDrag={props.onDrag} onSeek={props.onSeek} />
      )}
    </div>
  );
}
