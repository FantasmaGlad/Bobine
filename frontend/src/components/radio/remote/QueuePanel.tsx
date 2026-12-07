"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import RadioQueueList from "@/components/RadioQueueList";
import SearchBox from "@/components/SearchBox";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { getApiUrl } from "@/lib/api/apiUrl";
import { formatMinutes } from "@/lib/ui/format";
import { rankByQuery } from "@/lib/media/searchText";
import type { OutputId } from "@/lib/outputs/outputs";
import { useRadioQueue } from "@/lib/radio/useRadioQueue";
import type { RadioState } from "@/lib/radio/useRadioSocket";
import QueueSearchResult from "./QueueSearchResult";
import type { RadioTrackSearchResult } from "./types";
import type { SendRadio } from "@/lib/playback/sendCommand";

function useTrackSearch() {
  const [allTracks, setAllTracks] = useState<RadioTrackSearchResult[]>([]);
  const [query, setQuery] = useState("");
  useEffect(() => {
    fetch(getApiUrl("/radio/tracks"), { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : []))
      .then(setAllTracks)
      .catch(() => setAllTracks([]));
  }, []);
  const results = useMemo(
    () =>
      query.trim()
        ? rankByQuery(allTracks, query, (track) => `${track.title} ${track.artist ?? ""} ${track.album ?? ""} ${track.genre ?? ""}`).slice(0, 8)
        : [],
    [allTracks, query],
  );
  const suggestions = useMemo(
    () => allTracks.flatMap((track) => [track.title, track.artist, track.album, track.genre].filter((x): x is string => !!x)),
    [allTracks],
  );
  return { query, setQuery, results, suggestions };
}

export default function QueuePanel({ outputId, state, sendCommand }: { outputId: OutputId; state: RadioState; sendCommand: SendRadio }) {
  const { t } = useAppSettings();
  const { query, setQuery, results, suggestions } = useTrackSearch();
  const { tracks, baseIndex, upcoming, reloading, loadMore } = useRadioQueue(outputId, state);
  const removeAt = useCallback(
    (index: number) => {
      if (!reloading) sendCommand("radio_remove_from_queue", { index });
    },
    [sendCommand, reloading],
  );
  const moveTo = useCallback(
    (from: number, to: number) => {
      if (!reloading) sendCommand("radio_move_in_queue", { from_index: from, to_index: to });
    },
    [sendCommand, reloading],
  );
  return (
    <div className="live-block">
      <div className="live-header">
        <h3>{t("radioRemote.queueTitle")}</h3>
        {upcoming > 0 && <span className="status-pill neutral">{upcoming}</span>}
      </div>
      {upcoming === 0 ? (
        <p className="live-empty">{t("radioRemote.queueEmpty")}</p>
      ) : (
        <>
          <p className="rq-summary">{t("radioRemote.queueSummary", { count: upcoming, duration: formatMinutes(state.upcoming_seconds, "0 min") })}</p>
          <RadioQueueList
            tracks={tracks}
            baseIndex={baseIndex}
            getApiUrl={getApiUrl}
            onRemove={removeAt}
            onMove={moveTo}
            onNearEnd={loadMore}
          />
        </>
      )}
      <h3 style={{ marginTop: "18px" }}>{t("radioRemote.addToQueueTitle")}</h3>
      <SearchBox
        className="filter-select"
        value={query}
        onChange={setQuery}
        suggestions={suggestions}
        placeholder={t("radioRemote.addToQueueSearchPlaceholder")}
      />
      {query.trim() && (
        <div className="rq-results">
          {results.length === 0 ? (
            <p className="live-empty">{t("radioRemote.noSearchResults")}</p>
          ) : (
            results.map((track) => <QueueSearchResult key={track.id} track={track} query={query} sendCommand={sendCommand} />)
          )}
        </div>
      )}
    </div>
  );
}
