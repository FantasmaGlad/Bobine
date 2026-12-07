import { useEffect, useRef, useState } from "react";

interface PlayingCourse {
  video_id?: number | null;
  title?: string | null;
  position_seconds: number;
  duration_seconds: number;
}

interface PlayedCourse {
  videoId: number;
  title: string;
  position: number;
  duration: number;
}

const PLAYING_THRESHOLD = 0.95;
const STOPPED_THRESHOLD = 0.90;

function reached(course: PlayedCourse, threshold: number): boolean {
  return course.duration > 0 && course.position / course.duration >= threshold;
}

export function useRatingPrompt(nowPlaying: PlayingCourse | null) {
  const [ratingCourse, setRatingCourse] = useState<{
    videoId: number;
    title: string;
  } | null>(null);
  const ratingShownForVideoRef = useRef<number | null>(null);
  const lastPlayingRef = useRef<PlayedCourse | null>(null);

  useEffect(() => {
    const promptOnce = (course: PlayedCourse, threshold: number) => {
      if (!reached(course, threshold) || ratingShownForVideoRef.current === course.videoId) return;
      ratingShownForVideoRef.current = course.videoId;
      setRatingCourse({ videoId: course.videoId, title: course.title });
    };
    if (nowPlaying && nowPlaying.video_id) {
      lastPlayingRef.current = {
        videoId: nowPlaying.video_id,
        title: nowPlaying.title || "",
        position: nowPlaying.position_seconds,
        duration: nowPlaying.duration_seconds,
      };
      promptOnce(lastPlayingRef.current, PLAYING_THRESHOLD);
    } else if (!nowPlaying && lastPlayingRef.current) {
      promptOnce(lastPlayingRef.current, STOPPED_THRESHOLD);
      lastPlayingRef.current = null;
    }
  }, [nowPlaying]);
  return [ratingCourse, setRatingCourse] as const;
}
