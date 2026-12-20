/** Small things every page shares: escaping, the credits, the library's folder. */
import type { Sample } from "./shot";

export const CREDIT = "Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0";
export const LICENCE = "https://creativecommons.org/licenses/by-nc-sa/2.0/";

/** The library files, next to the page: works from any folder. */
export const LIBRARY = "library/";

/** "data5/J09A" -> "data5__J09A", the name of its files. */
export const fileName = (id: string): string => id.replace(/\//g, "__");

const ENTITY: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

/** Text made safe inside HTML or SVG. */
export const esc = (s: string): string => s.replace(/[&<>"']/g, c => ENTITY[c]);

/** 1335 -> "1,335". */
export const count = (n: number): string => n.toLocaleString("en-US");

/** How many patterns the library holds, for the pages that don't load its index. */
export const PATTERNS = "1,335";

/** A sample photo's place, author and licence, with their links. */
export const photoCredit = (s: Sample): string => `<a href="${esc(s.page)}" rel="noreferrer">${esc(s.place)}</a>, by ${esc(s.author)},
  <a href="${esc(s.licence_url)}" rel="license noreferrer">${esc(s.licence)}</a>`;
