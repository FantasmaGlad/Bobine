"use client";

import SignagePlayer from "@/components/signage/SignagePlayer";
import { useSignageLoop } from "@/components/signage/useSignageLoop";
import { useAppSettings } from "@/lib/settings/AppSettingsContext";
import type { DisplayChannel } from "@/lib/outputs/displayChannel";
import { DEFAULT_OUTPUT } from "@/lib/outputs/outputs";
import { useClientSnapshot } from "@/lib/ui/useClientSnapshot";
import { getDisplayChannel, useDisplayOutputRedirect } from "@/lib/outputs/useDisplayOutputRedirect";
import { useDisplayOutputs } from "@/lib/outputs/useDisplayOutputs";

export default function SignagePage() {
  const { t } = useAppSettings();
  const channel = useClientSnapshot<DisplayChannel>(() => getDisplayChannel("signage"), DEFAULT_OUTPUT);
  const outputs = useDisplayOutputs();
  useDisplayOutputRedirect("signage", outputs);
  const { entries } = useSignageLoop(channel);
  return <SignagePlayer entries={entries ?? []} emptyLabel={entries === null ? "" : t("signage.empty")} />;
}
