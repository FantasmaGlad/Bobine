const CASE_FOLDS: Record<string, string> = {
  ß: "ss", ẞ: "ss", ς: "σ", ſ: "s", µ: "μ", ﬀ: "ff", ﬁ: "fi", ﬂ: "fl", ﬃ: "ffi", ﬄ: "ffl", ﬅ: "st", ﬆ: "st",
};

function foldCharacters(text: string): string {
  return text.normalize("NFD").toLowerCase().replace(/[ßẞςſµﬀ-ﬆ]/g, (char) => CASE_FOLDS[char]).replace(/\p{Mn}/gu, "");
}

export function normalizeText(text: string): string {
  return foldCharacters(text).replace(/\s+/g, " ").trim();
}

export function queryTokens(query: string): string[] {
  const unique = new Set(normalizeText(query).split(" ").filter(Boolean));
  return [...unique];
}

export function matchesQuery(text: string, query: string): boolean {
  const tokens = queryTokens(query);
  if (tokens.length === 0) return true;
  const haystack = normalizeText(text);
  return tokens.every((token) => haystack.includes(token));
}

export function scoreMatch(text: string, query: string): number {
  const tokens = queryTokens(query);
  if (tokens.length === 0) return 1;
  const haystack = normalizeText(text);
  let score = 0;
  for (const token of tokens) {
    const at = haystack.indexOf(token);
    if (at < 0) return 0;
    if (at === 0) score += 6;
    else if (haystack[at - 1] === " " || /[-_/(]/.test(haystack[at - 1])) score += 4;
    else score += 1;
  }
  if (haystack.startsWith(normalizeText(query))) score += 4;
  return score;
}

export function rankByQuery<T>(items: readonly T[], query: string, getText: (item: T) => string): T[] {
  if (queryTokens(query).length === 0) return [...items];
  return items
    .map((item, index) => ({ item, index, score: scoreMatch(getText(item), query) }))
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score || a.index - b.index)
    .map((entry) => entry.item);
}

export function suggestFrom(candidates: readonly string[], query: string, limit = 6): string[] {
  const typed = normalizeText(query);
  if (!typed) return [];
  const seen = new Set<string>();
  const unique: string[] = [];
  for (const candidate of candidates) {
    const key = normalizeText(candidate);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    unique.push(candidate);
  }
  return rankByQuery(unique, query, (text) => text)
    .filter((text) => normalizeText(text) !== typed)
    .slice(0, limit);
}

export interface TextSegment {
  text: string;
  match: boolean;
}

export function highlightSegments(text: string, query: string): TextSegment[] {
  const tokens = queryTokens(query);
  if (tokens.length === 0 || !text) return [{ text, match: false }];
  let normalized = "";
  const origin: number[] = [];
  const owner: number[] = [];
  for (let i = 0; i < text.length; i++) {
    const piece = foldCharacters(text[i]);
    for (let k = 0; k < piece.length; k++) origin.push(i);
    owner.push(piece || i === 0 ? i : owner[i - 1]);
    normalized += piece;
  }
  const marked = new Array<boolean>(text.length).fill(false);
  for (const token of tokens) {
    let from = 0;
    for (;;) {
      const at = normalized.indexOf(token, from);
      if (at < 0) break;
      for (let k = at; k < at + token.length; k++) marked[origin[k]] = true;
      from = at + token.length;
    }
  }
  const segments: TextSegment[] = [];
  for (let i = 0; i < text.length; i++) {
    const match = marked[owner[i]];
    const last = segments[segments.length - 1];
    if (last && last.match === match) last.text += text[i];
    else segments.push({ text: text[i], match });
  }
  return segments;
}
