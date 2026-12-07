"use client";

import type { ComponentProps } from "react";
import CinemaHero from "@/components/cinema/CinemaHero";
import CourseRatingWidget from "@/components/CourseRatingWidget";
import NowPlayingCard from "@/components/grid/NowPlayingCard";
import type { CinemaVideo } from "@/lib/media/cinemaCatalog";

type CardProps = ComponentProps<typeof NowPlayingCard>;

interface Props {
  t: CardProps["t"];
  featured: CinemaVideo;
  onSelect: (video: CinemaVideo) => void;
  ratingCourse: { videoId: number; title: string } | null;
  onCloseRating: () => void;
  autoCloseSeconds: number;
  nowPlaying: CardProps["nowPlaying"] | null;
  stop: () => void;
  playPause: () => void;
  seekDelta: (delta: number) => void;
  commitSeek: (position: number) => void;
}

export default function GridHero({ t, featured, onSelect, ratingCourse, onCloseRating, autoCloseSeconds, nowPlaying, stop, playPause, seekDelta, commitSeek }: Props) {
  return (
    <CinemaHero featured={featured} onSelect={onSelect}>
      {ratingCourse ? (
        <CourseRatingWidget
          videoId={ratingCourse.videoId}
          courseTitle={ratingCourse.title}
          channel="cable"
          autoCloseSeconds={autoCloseSeconds}
          onClose={onCloseRating}
        />
      ) : nowPlaying ? (
        <NowPlayingCard
          t={t}
          nowPlaying={nowPlaying}
          handleNowPlayingStop={stop}
          handleNowPlayingPlayPause={playPause}
          handleNowPlayingSeekDelta={seekDelta}
          commitSeek={commitSeek}
        />
      ) : null}
    </CinemaHero>
  );
}
