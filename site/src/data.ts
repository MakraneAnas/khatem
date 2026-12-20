/** The library's index: loading, filtering, and the values to filter by. */
import { LIBRARY } from "./html";

export type Kind = "repeats" | "border" | "drawn";

export type Entry = {
  id: string, title: string, symmetry: string, stars: number[], regions: string[], kind: Kind,
  records: number, first: number | null, thumb: string,
};

export type Filter = { region?: string, star?: number, symmetry?: string, text?: string };

export async function loadIndex(): Promise<Entry[]> {
  const r = await fetch(LIBRARY + "index.json").catch(() => { throw new Error("This list isn't saved yet. Open it once with a connection."); });
  if (!r.ok) throw new Error(`The library's index is missing (${r.status}). Build it with: python -m khatem.library site`);
  return r.json();
}

/** Lower case, without accents: "Médersa" -> "medersa". */
export const fold = (s: string): string => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** The entries that pass every filter given. The text matches the title or the id. */
export function filterIndex(all: Entry[], f: Filter): Entry[] {
  const text = fold((f.text ?? "").trim());
  return all.filter(e =>
    (!f.region || e.regions.includes(f.region)) &&
    (f.star === undefined || e.stars.includes(f.star)) &&
    (!f.symmetry || e.symmetry === f.symmetry) &&
    (!text || fold(e.title).includes(text) || fold(e.id).includes(text)));
}

function counted<T extends string | number>(values: T[]): [T, number][] {
  const n = new Map<T, number>();
  for (const v of values) n.set(v, (n.get(v) ?? 0) + 1);
  return [...n].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
}

/** Each value with its count, the most frequent first. */
export function facets(all: Entry[]): { regions: [string, number][], stars: [number, number][], symmetries: [string, number][] } {
  return {
    regions: counted(all.flatMap(e => e.regions)),
    stars: counted(all.flatMap(e => e.stars)),
    symmetries: counted(all.map(e => e.symmetry).filter(s => s !== "")),
  };
}
