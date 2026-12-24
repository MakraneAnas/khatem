/** The one photo the pages share: chosen on Home, framed, then matched. It lives in memory only: a reload forgets it. */
import type { Corner } from "./frame";
import type { Answer } from "./recognise";

/** One of Home's photos, as src/khatem/phone.py lists them in samples.json. */
export type Sample = { file: string, thumb: string, place: string, corners: Corner[], patterns: string[],
  author: string, licence: string, licence_url: string, page: string };

/** What a photo by someone else is shown with. */
export type Credit = Pick<Sample, "place" | "author" | "licence" | "licence_url" | "page">;

/** A photo, its address for the page, its upright size as Khatem keeps it, the frame, and what was found. `asked` is when
 * [ Find ] was pressed, and `ms` how long it took from there to the drawings on screen (0 until then). */
export type Shot = { url: string, photo: Blob, w: number, h: number, corners: Corner[], answer: Answer | null,
  asked: number, ms: number, sample: Sample | null };

/** The first frame of a photo: 15% in from each side. */
export const START: Corner[] = [[.15, .15], [.85, .15], [.85, .85], [.15, .85]];

export const shot: { now: Shot | null } = { now: null };

/** Puts another photo in place of the one before. */
export function start(photo: Blob, size: { w: number, h: number }, sample: Sample | null): Shot {
  if (shot.now) URL.revokeObjectURL(shot.now.url);
  return shot.now = { url: URL.createObjectURL(photo), photo, ...size, corners: sample?.corners ?? START, answer: null,
    asked: 0, ms: 0, sample };
}
