import { getApiUrl } from "../api/apiUrl.ts";

export interface ProposedName {
  title: string;
  program: string;
  release: string;
}

export type NamedKind = "video" | "audio";

const MAX_NAMES_PER_REQUEST = 200;

function plainName(name: string): ProposedName {
  return { title: name.replace(/\.[^.]+$/, ""), program: "", release: "" };
}

async function requestNames(kind: NamedKind, names: string[], fetchImpl: typeof fetch): Promise<ProposedName[]> {
  try {
    const res = await fetchImpl(getApiUrl("/media/names"), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kind, names }),
    });
    const body: unknown = res.ok ? await res.json() : null;
    if (Array.isArray(body) && body.length === names.length) return body as ProposedName[];
    console.warn("Noms proposés indisponibles", res.status);
  } catch (err) {
    console.warn("Noms proposés indisponibles", err);
  }
  return names.map(plainName);
}

export async function proposeNames(kind: NamedKind, names: string[], fetchImpl: typeof fetch = fetch): Promise<ProposedName[]> {
  const proposed: ProposedName[] = [];
  for (let start = 0; start < names.length; start += MAX_NAMES_PER_REQUEST) {
    proposed.push(...await requestNames(kind, names.slice(start, start + MAX_NAMES_PER_REQUEST), fetchImpl));
  }
  return proposed;
}
