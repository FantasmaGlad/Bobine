import { useEffect, useState } from "react";
import { fetchSettings, putSettings } from "@/lib/settings/payload";

export function useAutoWebRendition() {
  const [autoGenerate, setAutoGenerate] = useState(false);

  useEffect(() => {
    fetchSettings().then((data) => setAutoGenerate(data?.auto_web_rendition === "true"));
  }, []);

  const toggleAutoGenerate = async (checked: boolean) => {
    setAutoGenerate(checked);
    try {
      const res = await putSettings({ auto_web_rendition: checked ? "true" : "false" });
      if (!res.ok) setAutoGenerate(!checked);
    } catch {
      setAutoGenerate(!checked);
    }
  };

  return { autoGenerate, toggleAutoGenerate };
}
