"use client";

import React, { useRef, useState } from "react";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import { useUploadManager } from "@/lib/uploads/UploadManager";
import { useToast } from "@/lib/ui/useToast";
import ActiveBackgroundBanner from "@/components/backgrounds/ActiveBackgroundBanner";
import BackgroundGrid from "@/components/backgrounds/BackgroundGrid";
import BackgroundInspector from "@/components/backgrounds/BackgroundInspector";
import BackgroundsHeader from "@/components/backgrounds/BackgroundsHeader";
import DeleteBackgroundModal from "@/components/backgrounds/DeleteBackgroundModal";
import PendingBackgrounds from "@/components/backgrounds/PendingBackgrounds";
import type { BackgroundItem } from "@/components/backgrounds/types";
import { useBackgroundLibrary } from "@/components/backgrounds/useBackgroundLibrary";
import { usePendingBackgrounds } from "@/components/backgrounds/usePendingBackgrounds";
import { outputIcon, showsBackground, useOutputPlayback, type OutputPlayback } from "@/components/backgrounds/useOutputPlayback";

export default function BackgroundsLibrary() {
  const { t } = useAppSettings();
  const outputs = useOutputPlayback();
  const { toast, showToast } = useToast();
  const [inspectingBg, setInspectingBg] = useState<BackgroundItem | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { addUploads, uploads } = useUploadManager();
  const { pendingSpecs, clearPendingSpecs, dragActive, addFiles, handleDrag, handleDrop, updatePendingSpec, removePendingSpec, submitPendingUploads } = usePendingBackgrounds(addUploads);
  const [toDelete, setToDelete] = useState<BackgroundItem | null>(null);
  const { backgrounds, defaultCoachBgId, loading, handleToggleDefaultCoach, deleteBackground } = useBackgroundLibrary(t, showToast, uploads);

  const handleBroadcast = (output: OutputPlayback, bg: BackgroundItem) => {
    output.sendCommand("load_background", { background_id: bg.id });
    showToast(t("backgrounds.launchedOnToast", { title: bg.title, output: t(`outputs.${output.id}`) }));
  };
  const confirmDelete = async () => {
    if (!toDelete) return;
    try {
      if ((await deleteBackground(toDelete)) && inspectingBg?.id === toDelete.id) setInspectingBg(null);
    } finally {
      setToDelete(null);
    }
  };

  const active = outputs.filter((output) => showsBackground(output));

  return (
    <div onDragEnter={handleDrag} onDragOver={handleDrag} onDragLeave={handleDrag} onDrop={handleDrop}>
      {toast && (
        <div className={`toast ${toast.type}`}>
          <span>{toast.message}</span>
        </div>
      )}
      <BackgroundsHeader t={t} fileInputRef={fileInputRef} addFiles={addFiles} />
      {active.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: "10px", marginBottom: "20px" }}>
          {active.map((output) => (
            <ActiveBackgroundBanner key={output.id} accent={output.wired ? "var(--accent-success)" : "var(--accent-primary)"}
              labelColor={output.wired ? "var(--accent-success-text)" : "var(--accent-text)"} icon={outputIcon(output)}
              label={`${t("backgrounds.onOutput", { output: t(`outputs.${output.id}`) })} · ${t("backgrounds.onScreenNow")}`}
              title={output.state.current_background?.title} stopLabel={t("backgrounds.stop")} onStop={() => output.sendCommand("stop")} />
          ))}
        </div>
      )}
      {(dragActive || pendingSpecs.length > 0) && (
        <PendingBackgrounds
          t={t} dragActive={dragActive} pendingSpecs={pendingSpecs} fileInputRef={fileInputRef}
          handleDrag={handleDrag} handleDrop={handleDrop} updatePendingSpec={updatePendingSpec}
          removePendingSpec={removePendingSpec} submitPendingUploads={submitPendingUploads} clearPendingSpecs={clearPendingSpecs}
        />
      )}
      <BackgroundGrid t={t} loading={loading} backgrounds={backgrounds} defaultCoachBgId={defaultCoachBgId}
        outputs={outputs} onInspect={setInspectingBg} onDelete={setToDelete} />
      {inspectingBg && (
        <BackgroundInspector
          t={t} bg={inspectingBg} isDefault={defaultCoachBgId === inspectingBg.id} onClose={() => setInspectingBg(null)}
          onToggleDefault={handleToggleDefaultCoach} outputs={outputs} onBroadcast={handleBroadcast} onDelete={setToDelete}
        />
      )}
      {toDelete && <DeleteBackgroundModal t={t} target={toDelete} onCancel={() => setToDelete(null)} onConfirm={confirmDelete} />}
    </div>
  );
}
