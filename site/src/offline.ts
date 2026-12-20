/** What lets Khatem work without signal: the service worker (sw.js), and the library's patterns kept in one file. */
import type { Pattern } from "./draw";
import { RUNTIME, unpack } from "./files";
import { LIBRARY, fileName } from "./html";

type Where = Record<string, [number, number]>;   // where each pattern's file starts in the pack, and its length

/** One pattern out of the pack, or null when it isn't in it. */
export async function take(pack: Blob, where: Where, name: string): Promise<Pattern | null> {
  if (!Object.hasOwn(where, name)) return null;
  const [start, length] = where[name], file = new Uint8Array(await pack.slice(start, start + length).arrayBuffer());
  return JSON.parse(new TextDecoder().decode(await unpack(file)));
}

const find = (path: string): Promise<Response | undefined> => caches.match(path, { ignoreSearch: true, ignoreVary: true });

async function openPack(): Promise<[Blob, Where] | null> {
  const [pack, where] = await Promise.all([find(LIBRARY + "patterns.bin"), find(LIBRARY + "patterns.json")]);
  return pack && where ? [await pack.blob(), await where.json()] : null;
}

let library: Promise<[Blob, Where] | null> | undefined;

/** A pattern from the pack, or null when the pack isn't on this phone, or not yet. */
export async function kept(id: string): Promise<Pattern | null> {
  try {
    const found = await (library ??= openPack());
    if (found) return await take(...found, fileName(id));
  } catch { /* some browsers keep nothing: a private window, an address that isn't secure */ }
  library = undefined;   // it may come later
  return null;
}

/** Starts the service worker, on the built site only, and says when it's in charge of this page: true, or false when it
 * can't be. On a weak signal it may have failed to start, so each call tries again. */
const inCharge = (): Promise<boolean> => new Promise(done => {
  const sw = navigator.serviceWorker;
  if (!import.meta.env.PROD || !sw) return done(false);
  if (sw.controller) done(true); else sw.addEventListener("controllerchange", () => done(true), { once: true });
  // Refused, or passed over, as a hard reload does: the site works as before, with a connection.
  sw.register("sw.js").then(r => { if (r.active && !sw.controller) done(false); }, () => done(false));
});

let waiting: Promise<unknown> | undefined;

/** Once the service worker is in charge, or ten seconds after the page came: it keeps nothing of what is fetched before. */
export const ready = (): Promise<unknown> => waiting ??= Promise.race([inCharge(), new Promise(done => setTimeout(done, 10000))]);

/** Fetches what isn't kept yet of all that Khatem needs without signal; the service worker keeps what passes. The network
 * and what runs it are looked at too: on a very slow connection they may have come before the service worker. */
export async function keepRest(): Promise<void> {
  const keep = async (path: string): Promise<Response> => await find(path) ?? new Response(await (await fetch(path)).blob());
  const { file } = await (await keep("model/model.json")).json();
  const library = ["patterns.json", "patterns.bin", "index.json", "map.json"].map(f => LIBRARY + f);
  for (const path of [`model/${file}`, ...Object.values(RUNTIME), ...library]) await keep(path);
}

let keeping = false;

/** After an answer, all of it is worth keeping: once the browser has nothing better to do, or after five seconds. Not for
 * a visitor who asked to save data. */
export function keepAll(): void {
  if ((navigator as { connection?: { saveData?: boolean } }).connection?.saveData) return;
  const all = async (): Promise<void> => {
    if (!await inCharge() || keeping) return;
    keeping = true;
    try { await keepRest(); } catch { keeping = false; }   // no signal: after the next answer, then
  };
  if ("requestIdleCallback" in window) requestIdleCallback(all, { timeout: 5000 }); else setTimeout(all, 5000);
}

/** Threads on the processor need two headers that only the service worker adds, so without WebGPU a first visit loads the
 * page again: once, and not if the visitor has touched it already. */
export async function isolate(): Promise<void> {
  if (crossOriginIsolated || !navigator.serviceWorker?.controller) return;
  const { gpu } = navigator as { gpu?: { requestAdapter: () => Promise<unknown> } };
  if (await gpu?.requestAdapter().catch(() => null) || navigator.userActivation?.hasBeenActive !== false) return;
  try {
    if (sessionStorage.getItem("khatem-reloaded")) return;
    sessionStorage.setItem("khatem-reloaded", "yes");
  } catch { return; }   // without a place to note it, it could go on for ever
  location.reload();
}
