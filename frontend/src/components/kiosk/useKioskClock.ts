import { useState } from "react";
import { useNextCourse } from "@/lib/media/useNextCourse";
import { useServerClock } from "@/lib/server/useServerClock";
import type { OutputId } from "@/lib/outputs/outputs";

export function useKioskClock(channel: OutputId) {
  const [mountedAt] = useState(() => new Date());
  const now = useServerClock() ?? mountedAt;
  const nextCourse = useNextCourse(channel);
  return { now, nextCourse };
}
