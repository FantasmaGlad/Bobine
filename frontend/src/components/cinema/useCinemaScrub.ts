"use client";

import type { RefObject } from "react";
import { useSeekHud } from "@/components/SeekOsd";
import { chapterJumpTarget, type Chapter } from "@/lib/media/chapters";
import { useScrubber } from "@/lib/player/useScrubber";
import type { useCinemaSession } from "./useCinemaSession";

interface Scrub {
  videoRef: RefObject<HTMLVideoElement | null>;
  chapters: Chapter[];
  seekBy: (delta: number) => void;
  setPosition: ReturnType<typeof useCinemaSession>["setPosition"];
  setCinemaSync: ReturnType<typeof useCinemaSession>["setCinemaSync"];
  wakeControls: () => void;
}

export function useCinemaScrub({ videoRef, chapters, seekBy, setPosition, setCinemaSync, wakeControls }: Scrub) {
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
  return { scrubHud, scrub };
}
