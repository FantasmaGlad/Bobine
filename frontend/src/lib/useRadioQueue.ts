import { useCallback, useEffect, useMemo, useState } from "react";
import { getApiUrl } from "@/lib/apiUrl";
import type { OutputId } from "@/lib/outputs";
import { keptTracks, missingPage, QUEUE_PAGE, type LoadedQueue } from "@/lib/radioQueue";
import type { RadioState, RadioTrackInfo } from "@/lib/useRadioSocket";

const NOTHING: LoadedQueue<RadioTrackInfo> = { revision: -1, first: 0, tracks: [] };

export function useRadioQueue(outputId: OutputId, state: Pick<RadioState, "index" | "queue_length" | "queue_revision">) {
  const [loaded, setLoaded] = useState(NOTHING);
  const [wanted, setWanted] = useState(QUEUE_PAGE);
  const revision = state.queue_revision;
  const first = state.index === null ? state.queue_length : state.index + 1;
  const upcoming = Math.max(0, state.queue_length - first);
  const tracks = useMemo(() => keptTracks(loaded, revision, first), [loaded, revision, first]);
  const missing = missingPage(tracks.length, wanted, upcoming);

  useEffect(() => {
    if (missing === 0) return;
    let cancelled = false;
    fetch(getApiUrl(`/outputs/${outputId}/radio/queue?offset=${first + tracks.length}&limit=${missing}`), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : Promise.reject(new Error(String(res.status)))))
      .then((page: RadioTrackInfo[]) => {
        if (!cancelled) setLoaded({ revision, first, tracks: [...tracks, ...page] });
      })
      .catch((err) => console.warn("Lecture de la file radio impossible", err));
    return () => {
      cancelled = true;
    };
  }, [outputId, revision, first, tracks, missing]);

  const loadMore = useCallback(() => setWanted(tracks.length + QUEUE_PAGE), [tracks.length]);
  const shown = tracks.length === 0 && missing > 0 ? loaded : { first, tracks };
  return { tracks: shown.tracks, baseIndex: shown.first, upcoming, loadMore: tracks.length < upcoming ? loadMore : undefined };
}
