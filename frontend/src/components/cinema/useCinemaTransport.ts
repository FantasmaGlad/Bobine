"use client";

import { useCallback, useState } from "react";
import { useSeekHud } from "@/components/SeekOsd";
import { seekWhenReady } from "@/components/cinema/media";
import { cinemaRemoteKeys } from "@/components/cinema/remoteKeys";
import { chapterJumpTarget, type Chapter } from "@/lib/media/chapters";
import { useKioskRemote } from "@/lib/input/useKioskRemote";
import { useScrubber } from "@/lib/player/useScrubber";
import { adjustMediaVolume, type VolumeState } from "@/lib/player/volumeHud";
import type { useCinemaDecks } from "./useCinemaDecks";
import type { useCinemaSession } from "./useCinemaSession";

interface Transport {
  decks: ReturnType<typeof useCinemaDecks>;
  session: ReturnType<typeof useCinemaSession>;
  chapters: Chapter[];
  wakeControls: () => void;
  showVolumeHud: (state: VolumeState) => void;
}

export function useCinemaTransport({ decks, session, chapters, wakeControls, showVolumeHud }: Transport) {
  const { deckA, deckB, videoRef, needsTap, setIsPlaying, setNeedsTap } = decks;
  const { setCinemaSync, setPosition } = session;
  const [standby, setStandby] = useState(false);
  const [seekDrag, setSeekDrag] = useState<number | null>(null);

  const playPause = () => {
    const el = videoRef.current;
    if (!el) return;
    setCinemaSync(null);
    if (needsTap) {
      el.play().then(() => { setIsPlaying(true); setNeedsTap(false); }).catch(() => {});
    } else if (el.paused) {
      el.play().then(() => setIsPlaying(true)).catch(() => {});
    } else {
      el.pause();
      setIsPlaying(false);
    }
  };

  const seekBy = (delta: number) => {
    const el = videoRef.current;
    if (!el) return;
    setCinemaSync(null);
    const target = Math.max(0, Math.min((el.currentTime || 0) + delta, el.duration || 0));
    el.currentTime = target;
    setPosition(target);
    wakeControls();
  };

  const scrubber = useScrubber();
  const [scrubHud, showScrubHud] = useSeekHud();
  const scrub = (direction: 1 | -1) => {
    const el = videoRef.current;
    if (!el) return;
    scrubber.press(direction, el.currentTime || 0, el.duration || 0, {
      onPreview: (seconds) => {
        setPosition(seconds);
        showScrubHud({ position: seconds, duration: el.duration || 0 });
        wakeControls();
      },
      onCommit: (seconds) => {
        setCinemaSync(null);
        if (videoRef.current) videoRef.current.currentTime = seconds;
      },
      onChapter: (dir, from) => {
        const target = chapterJumpTarget(chapters, from, dir === 1 ? "next" : "prev");
        if (target === null) return false;
        seekBy(target - (videoRef.current?.currentTime || 0));
        showScrubHud({ position: target, duration: el.duration || 0 });
        return true;
      },
    });
  };

  const seekTo = (value: number) => {
    setSeekDrag(null);
    setCinemaSync(null);
    if (videoRef.current) seekWhenReady(videoRef.current, value);
    setPosition(value);
  };

  const changeVolume = useCallback((delta: number, toggleMute = false) => {
    showVolumeHud(adjustMediaVolume([deckA.current, deckB.current], delta, toggleMute));
    wakeControls();
  }, [showVolumeHud, wakeControls, deckA, deckB]);

  useKioskRemote(() => cinemaRemoteKeys({
    phase: session.phase, standby, setStandby, volume: changeVolume, playPause, back: session.backToMenu, seekBy, scrub,
    chapter: (direction) => {
      const el = videoRef.current;
      const target = el ? chapterJumpTarget(chapters, el.currentTime || 0, direction) : null;
      if (el && target !== null) seekBy(target - (el.currentTime || 0));
    },
    playNext: () => { if (session.upNext) session.handleSelect(session.upNext); },
  }));

  return { standby, seekDrag, setSeekDrag, scrubHud, playPause, seekTo };
}
