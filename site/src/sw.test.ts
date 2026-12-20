import { readFileSync } from "node:fs";
import { expect, test } from "vitest";

const HERE = "https://khatem.test/app/";
type Server = (path: string, cache?: string) => Response;
type Asked = { url: string, cache?: string };

/** A browser's caches, in memory, for the real sw.js: each `version` is a build, filled in as vite.config.ts does. */
function browser() {
  const held = new Map<string, Map<string, Response>>();
  const key = (r: Asked | string): string => new URL(typeof r === "string" ? r : r.url, HERE).href.split("?")[0];
  const caches = {
    keys: async () => [...held.keys()], delete: async (name: string) => held.delete(name),
    open: async (name: string) => {
      const c = held.get(name) ?? new Map<string, Response>(); held.set(name, c);
      return { put: async (r: Asked, a: Response) => { c.set(key(r), a); }, match: async (r: Asked | string) => c.get(key(r))?.clone(),
        addAll: async (all: Asked[]) => { for (const r of all) c.set(key(r), await net(r)); } };
    },
    match: async (r: Asked | string) => [...held.values()].map(c => c.get(key(r))).find(a => a)?.clone(),
  };
  let server: Server, on: Record<string, (e: object) => void>;
  const net = async (r: Asked, o?: Asked) => server(r.url.slice(HERE.length), o?.cache ?? r.cache);
  const event = async (type: string, e = {}): Promise<Response | undefined> => {
    let answer: Promise<Response> | undefined;
    const later: Promise<unknown>[] = [];
    on[type]({ ...e, respondWith: (a: Promise<Response>) => { answer = a; }, waitUntil: (p: Promise<unknown>) => later.push(p) });
    const r = (await answer)?.clone();
    await (await answer)?.arrayBuffer(); await Promise.all(later);
    return r;
  };
  return {
    version: async (names: object, first: object, s: Server) => {
      server = s; on = {};
      const given = { registration: { scope: HERE }, caches, fetch: net, skipWaiting: async () => {}, clients: { claim: async () => {} },
        addEventListener: (type: string, f: (e: object) => void) => { on[type] = f; },
        Request: function (path: string, o: object) { return { url: new URL(path, HERE).href, ...o }; } };
      const source = readFileSync(new URL("./sw.js", import.meta.url), "utf-8");
      new Function(...Object.keys(given), source.replace("__NAMES__", JSON.stringify(names)).replace("__FIRST__", JSON.stringify(first)))(...Object.values(given));
      await event("install"); await event("activate");
    },
    ask: async (path: string, o = {}) => (await event("fetch", { request: { url: HERE + path, method: "GET", mode: "cors", cache: "default", ...o } }))!.text(),
    names: async () => (await caches.keys()).map(n => n.split(" ").at(-1)),
  };
}

test("a file is asked of the server once, then kept, and a damaged one is replaced", async () => {
  const asked: (string | undefined)[] = [], b = browser();
  await b.version({ site: "site-1", model: "model-1" }, {}, (_, cache) => { asked.push(cache); return new Response(`copy ${asked.length}`); });
  expect(await b.ask("model/model.json")).toBe("copy 1");
  expect(await b.ask("model/model.json")).toBe("copy 1");
  expect(await b.ask("model/model.json", { cache: "reload" })).toBe("copy 2");   // the page couldn't read the first
  expect(await b.ask("model/model.json")).toBe("copy 2");
  // "no-cache": the browser's own copy may be from before an update, so the server has to say that nothing changed
  expect(asked).toEqual(["no-cache", "reload"]);
});
test("the page is asked of the server each time, so an update shows at once", async () => {
  const asked: (string | undefined)[] = [], b = browser();
  await b.version({ site: "site-1" }, {}, (_, cache) => { asked.push(cache); return new Response(`page ${asked.length}`); });
  expect([await b.ask("", { mode: "navigate" }), await b.ask("", { mode: "navigate" })]).toEqual(["page 1", "page 2"]);
  expect(asked).toEqual(["no-cache", "no-cache"]);
});
test("after an update, a page opened before it still finds its scripts, and the next page is the new one", async () => {
  const b = browser(), gone: Server = () => new Response("gone", { status: 503 });
  for (const v of [1, 2, 3]) {
    let online = true;
    await b.version({ site: `site-${v}`, model: `model-${v}` }, { site: ["./", `assets/${v}.js`], model: ["model/model.json"] },
      path => online ? new Response(`${path || "page"} of version ${v}`) : gone(path));
    online = false;
    expect(await b.ask("", { mode: "navigate" })).toBe(`page of version ${v}`);
    expect(await b.ask("model/model.json")).toBe(`model/model.json of version ${v}`);
    if (v > 1) expect(await b.ask(`assets/${v - 1}.js`)).toBe(`assets/${v - 1}.js of version ${v - 1}`);
  }
  expect((await b.names()).sort()).toEqual(["model-3", "site-2", "site-3"]);   // nothing older stays
});
