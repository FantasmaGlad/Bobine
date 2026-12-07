import { useCallback, useEffect, useMemo, useState } from "react";
import { getApiUrl } from "@/lib/api/apiUrl";
import type { OutputId } from "@/lib/outputs/outputs";
import { keptTracks, missingPage, QUEUE_PAGE, QUEUE_RETRY_MS, reachedEnd, type LoadedQueue } from "@/lib/radio/radioQueue";
import type { RadioState, RadioTrackInfo } from "@/lib/radio/useRadioSocket";

const NOTHING: LoadedQueue<RadioTrackInfo> = { revision: -1, first: 0, tracks: [], ended: false };

export function useRadioQueue(outputId: OutputId, state: Pick<RadioState, "index" | "queue_length" | "queue_revision">) {
  const [loaded, setLoaded] = useState(NOTHING);
  const [wanted, setWanted] = useState(QUEUE_PAGE);
  const [attempt, setAttempt] = useState(0);
  const revision = state.queue_revision;
  const first = state.index === null ? state.queue_length : state.index + 1;
  const upcoming = Math.max(0, state.queue_length - first);
  const tracks = useMemo(() => keptTracks(loaded, revision, first), [loaded, revision, first]);
  const missing = reachedEnd(loaded, revision, first) ? 0 : missingPage(tracks.length, wanted, upcoming);

  useEffect(() => {
    if (missing === 0) return;
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout> | null = null;
    fetch(getApiUrl(`/outputs/${outputId}/radio/queue?offset=${first + tracks.length}&limit=${missing}`), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then((page: RadioTrackInfo[]) => {
        if (!cancelled) setLoaded({ revision, first, tracks: [...tracks, ...page], ended: page.length < missing });
      })
      .catch((err) => {
        console.warn("Lecture de la file radio impossible", err);
        if (!cancelled) retry = setTimeout(() => setAttempt((count) => count + 1), QUEUE_RETRY_MS);
      });
    return () => {
      cancelled = true;
      if (retry !== null) clearTimeout(retry);
    };
  }, [outputId, revision, first, tracks, missing, attempt]);

  const reloading = tracks.length === 0 && missing > 0;
  const shown = reloading ? loaded : { first, tracks };
  const loadMore = useCallback(() => setWanted((current) => Math.max(current, tracks.length + QUEUE_PAGE)), [tracks.length]);
  return { tracks: shown.tracks, baseIndex: shown.first, upcoming, reloading, loadMore: !reloading && missing === 0 && tracks.length < upcoming && !reachedEnd(loaded, revision, first) ? loadMore : undefined };
}
