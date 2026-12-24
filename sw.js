/** The service worker: it keeps what Khatem is made of, so that it works without signal. The build fills in its two
 * constants (vite.config.ts): each cache's name, made from what it holds, and the files to keep at once. */
const NAMES = {"site":"site-dfef8969","ort":"ort-3ca2f72b","model":"model-962fb490","library":"library-2d97a6d5","samples":"samples-82b05d53","results":"results-2ea7d129"};
const FIRST = {"site":["assets/bricolage-grotesque-latin-ext-wght-normal-CcLUaPy7.woff2","assets/bricolage-grotesque-latin-wght-normal-DLoelf7F.woff2","assets/bricolage-grotesque-vietnamese-wght-normal-BUzh504Q.woff2","assets/index-CDmOFN5w.js","assets/index-lqkPQNtc.css","assets/recognise.worker-CW9iyhMW.js","icon-180.png","icon-192.png","icon-512-full.png","icon-512.png","icon.svg","./","manifest.webmanifest"],"samples":["samples/3a07adbf7dc9-thumb.webp","samples/3cf9d1758349-thumb.webp","samples/3f459d906c09-thumb.webp","samples/8c865514d9ba-thumb.webp","samples/dcd141132618-thumb.webp","samples/samples.json"]};
const WAIT = 3000;   // for the network, when there is a page to show instead: a weak signal may never answer

const MINE = `khatem ${new URL(registration.scope).pathname} `;   // other sites may live at the same address
const cacheOf = kind => caches.open(MINE + NAMES[kind]);
// Without ignoreVary, a kept script is refused: servers add "Vary: Origin".
const kept = request => caches.match(request, { ignoreSearch: true, ignoreVary: true });

/** The first visit's own requests went past this worker, so it asks for them again, mostly from the browser's cache. */
addEventListener("install", e => e.waitUntil((async () => {
  await Promise.all(Object.entries(FIRST).map(async ([kind, files]) =>
    (await cacheOf(kind)).addAll(files.map(f => new Request(f, { cache: "no-cache" })))));
  await skipWaiting();
})()));

/** What an update replaces is deleted, but for the pages of the version before: one of them may still be open, and need a
 * script it hasn't asked for yet. */
addEventListener("activate", e => e.waitUntil((async () => {
  const now = Object.values(NAMES).map(name => MINE + name);
  const old = (await caches.keys()).filter(name => name.startsWith(MINE) && !now.includes(name));   // the oldest first
  const before = old.filter(name => name.startsWith(MINE + "site-")).at(-1);
  for (const name of old) if (name !== before) await caches.delete(name);
  await clients.claim();
})()));

/** With these two headers a page may share memory between threads: the runtime uses four on the processor, not one. */
function isolated(r) {
  if (r.status === 0) return r;   // a redirect, which the browser follows itself
  const headers = new Headers(r.headers);
  headers.set("Cross-Origin-Opener-Policy", "same-origin");
  headers.set("Cross-Origin-Embedder-Policy", "require-corp");
  return new Response(r.body, { status: r.status, statusText: r.statusText, headers });
}

/** What the server has now. The browser's own copy may be from before an update, up to ten minutes on GitHub Pages: it
 * serves only if the server says that nothing changed. */
const ask = request => fetch(request, { cache: request.cache === "reload" ? "reload" : "no-cache" });

/** The page: the network's when it answers, so that a new version shows at once; otherwise the kept one. */
async function page(request) {
  const fresh = ask(request), late = new Promise(done => setTimeout(done, WAIT));
  const r = await Promise.race([fresh.catch(() => null), late]);
  return r && r.status < 500 ? r : await (await cacheOf("site")).match("./", { ignoreVary: true }) ?? fresh;
}

/** Everything else: the kept one, otherwise the network's, which is kept if it comes whole. A page that finds a kept file
 * damaged asks with "reload", and gets a new one. */
async function file(e) {
  const mine = e.request.cache === "reload" ? null : await kept(e.request);
  if (mine) return mine;
  const r = await ask(e.request), folder = e.request.url.slice(registration.scope.length).split("/")[0];
  if (r.status === 200) {
    const copy = r.clone();
    e.waitUntil(cacheOf(Object.hasOwn(NAMES, folder) ? folder : "site").then(c => c.put(e.request, copy)).catch(() => {}));
  }
  return r;
}

addEventListener("fetch", e => {
  if (e.request.method !== "GET" || !e.request.url.startsWith(registration.scope)) return;
  e.respondWith((e.request.mode === "navigate" ? page(e.request) : file(e)).then(isolated));
});
