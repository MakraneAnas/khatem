/** The walls that Khatem doesn't know, kept in this browser until someone exports or deletes them: the framed part, the date, a
 * place if one was typed, and the five closest patterns. Nothing is sent. */
import { download } from "./export";
import { CREDIT, LICENCE, cataloguePage, esc, percent, photoCredit } from "./html";
import { loadPattern } from "./pattern";
import { patternHash } from "./router";
import type { Credit } from "./shot";
import type { Match } from "./vote";
import { zip } from "./zip";

/** `credit` is a sample photo's; a visitor's own has none. */
export type Item = { id: number, date: string, place: string, photo: Blob, sure: boolean, matches: Match[], credit: Credit | null };

export const REFUSED = "This browser won't let Khatem save here. A private window or a full phone does that.";

const opened = (): Promise<IDBDatabase> => new Promise((done, fail) => {
  const r = indexedDB.open("khatem", 1);
  r.onupgradeneeded = () => r.result.createObjectStore("saved", { keyPath: "id", autoIncrement: true });
  r.onsuccess = () => done(r.result);
  r.onerror = () => fail(r.error);
});

/** One question to the store. It's answered once the answer is safe on the disk. */
async function ask<T>(mode: IDBTransactionMode, what: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  try {
    const db = await opened();
    try {
      const t = db.transaction("saved", mode), r = what(t.objectStore("saved"));
      return await new Promise((done, fail) => { t.oncomplete = () => done(r.result); t.onabort = () => fail(t.error); });
    } finally { db.close(); }
  } catch { throw new Error(REFUSED); }
}

export async function add(item: Omit<Item, "id">): Promise<number> {
  const id = await ask("readwrite", s => s.add(item)) as number;
  void navigator.storage?.persist?.().catch(() => {});   // asks the browser not to clear it when it runs short of room
  return id;
}
export const all = async (): Promise<Item[]> => (await ask<Item[]>("readonly", s => s.getAll())).reverse();   // the newest first
export const remove = (id: number): Promise<void> => ask<undefined>("readwrite", s => s.delete(id));

/** "2026-12-24", by the visitor's own clock. */
const day = (d: Date): string => [d.getFullYear(), d.getMonth() + 1, d.getDate()].map(n => String(n).padStart(2, "0")).join("-");

/** What an export holds: saved.json, and the photos that it names. */
export async function bundle(items: Item[], now: Date): Promise<{ name: string, data: Uint8Array }[]> {
  const named = items.map(x => ({ ...x, file: `photos/${day(new Date(x.date))}-${x.id}.jpg` }));
  const walls = named.map(({ file, date, place, sure, matches, credit }) => ({ photo: file, date, place: place || null, sure,
    closest: matches.map(m => ({ pattern: m.id, votes: Math.round(1000 * m.share) / 1000, page: cataloguePage(m.id) })), credit }));
  const text = JSON.stringify({ from: "Khatem", exported: now.toISOString(), patterns: CREDIT, licence: LICENCE, walls }, null, 1);
  return [{ name: "saved.json", data: new TextEncoder().encode(text) },
    ...await Promise.all(named.map(async x => ({ name: x.file, data: new Uint8Array(await x.photo.arrayBuffer()) })))];
}

let urls: string[] = [];   // the photos on the page

const wall = (x: Item): string => {
  const when = new Date(x.date).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }), url = URL.createObjectURL(x.photo);
  urls.push(url);
  return `<li data-id="${x.id}"><img src="${url}" alt="The part of the wall that was framed">
    <div><h2>${esc(x.place || x.credit?.place || "No place given")}</h2>
      <p class="dim">${when}${x.credit ? `. Photo: ${photoCredit(x.credit)}, straightened here` : ""}</p>
      <p>${x.sure ? "The closest patterns were:" : "Khatem wasn't sure. The closest patterns were:"}</p>
      <ol>${x.matches.map(m => `<li><a href="${esc(patternHash(m.id))}" data-p="${esc(m.id)}">${esc(m.id)}</a> <span class="dim">${percent(m.share)}</span></li>`).join("")}</ol>
      <button type="button">Delete</button></div></li>`;
};

export async function savedPage(root: HTMLElement): Promise<void> {
  const items = await all();
  for (const u of urls) URL.revokeObjectURL(u);
  urls = [];
  root.innerHTML = `<h1 tabindex="-1">Saved walls</h1>` + (items.length ? `
    <p class="lead">They are in this browser only. Clearing its data deletes them, so export those you care about.</p>
    <p><button type="button" class="export-all">Export all</button> <span class="dim" role="status"></span></p>
    <ul class="walls">${items.map(wall).join("")}</ul>` : `
    <p class="lead">Nothing here yet. When Khatem doesn't know a pattern, open "None of these" under its answers and save the wall.
      It stays in this browser, until you export it or delete it.</p>`);
  if (!items.length) return;

  const said = root.querySelector<HTMLElement>("[role=status]")!;
  root.querySelector(".export-all")!.addEventListener("click", async () => {
    const now = new Date(), name = `khatem-saved-${day(now)}.zip`;
    try { download(name, zip(await bundle(await all(), now), now), "application/zip"); said.textContent = `Saved ${name}: the photos, and saved.json with the rest.`; }
    catch (e) { said.textContent = e instanceof Error ? e.message : String(e); }
  });
  for (const li of root.querySelectorAll<HTMLElement>(".walls > li")) {
    const b = li.querySelector("button")!;
    let sure = 0;
    b.addEventListener("click", async () => {
      if (!sure) {   // the first press asks, the second deletes
        b.textContent = "Delete it for good?";
        sure = window.setTimeout(() => { sure = 0; b.textContent = "Delete"; }, 4000);
        return;
      }
      clearTimeout(sure);
      try { await remove(Number(li.dataset.id)); await savedPage(root); root.querySelector("h1")!.focus(); }
      catch (e) { b.textContent = e instanceof Error ? e.message : String(e); }
    });
  }
  await Promise.all([...root.querySelectorAll<HTMLElement>("[data-p]")].map(a =>
    loadPattern(a.dataset.p!).then(p => { a.textContent = p.title; }, () => {})));   // its id says enough when it can't be loaded
}
