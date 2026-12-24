/** Headless Edge, driven over its own debugging protocol: no package needed. */
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync, existsSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
export const sleep = ms => new Promise(r => setTimeout(r, ms));
export async function browser(flags = []) {
  const dir = mkdtempSync(join(tmpdir(), "khatem-edge-"));
  const proc = spawn(EDGE, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${dir}`, "--no-first-run", "--hide-scrollbars", "--mute-audio", ...flags, "about:blank"], { stdio: "ignore" });
  const portFile = join(dir, "DevToolsActivePort");
  for (let i = 0; i < 100 && !existsSync(portFile); i++) await sleep(100);
  await sleep(100);
  const port = readFileSync(portFile, "utf-8").split("\n")[0];
  return {
    async page({ w = 1280, h = 800, dpr = 1, mobile = false, dark = false } = {}) {
      const t = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
      const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
      let id = 0; const waiting = new Map(), on = new Map(), logs = [];
      ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { const [ok, no] = waiting.get(d.id); waiting.delete(d.id); d.error ? no(new Error(d.error.message)) : ok(d.result); } else for (const f of on.get(d.method) ?? []) f(d.params); };
      const send = (method, params = {}, ms = 25000) => new Promise((ok, no) => { const n = ++id, stop = setTimeout(() => { waiting.delete(n); no(new Error(`${method} took over ${ms} ms`)); }, ms);
        waiting.set(n, [r => { clearTimeout(stop); ok(r); }, e => { clearTimeout(stop); no(e); }]); ws.send(JSON.stringify({ id: n, method, params })); });
      const listen = (method, f) => on.set(method, [...(on.get(method) ?? []), f]);
      await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable"); await send("Network.enable");
      listen("Runtime.exceptionThrown", e => logs.push("exception: " + (e.exceptionDetails.exception?.description ?? e.exceptionDetails.text)));
      listen("Log.entryAdded", e => { if (e.entry.level === "error") logs.push("log: " + e.entry.text + " " + (e.entry.url ?? "")); });
      listen("Runtime.consoleAPICalled", e => { if (e.type === "error") logs.push("console: " + e.args.map(a => a.value ?? a.description).join(" ")); });
      const size = (w, h) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: dpr, mobile });
      await size(w, h);
      if (mobile) await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
      await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
      const js = async code => { const r = await send("Runtime.evaluate", { expression: code, awaitPromise: true, returnByValue: true, userGesture: true });
        if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text); return r.result.value; };
      const until = async (code, ms = 20000) => { const t = Date.now(); for (;;) { if (await js(code).catch(() => false)) return Date.now() - t; if (Date.now() - t > ms) throw new Error("waited too long for " + code); await sleep(50); } };
      const go = async (url, ready = "document.readyState === 'complete'") => { await send("Page.navigate", { url }); await sleep(150); await until(ready); };
      const shot = async (file, full = false) => {
        let clip;
        if (full) { const H = await js("Math.ceil(document.documentElement.scrollHeight)"); await size(w, H); await sleep(400); clip = { x: 0, y: 0, width: w, height: H, scale: 1 }; }
        const r = await send("Page.captureScreenshot", { format: file.endsWith(".jpg") ? "jpeg" : "png", ...(file.endsWith(".jpg") ? { quality: 92 } : {}), ...(clip ? { clip, captureBeyondViewport: true } : {}) });
        writeFileSync(file, Buffer.from(r.data, "base64")); if (full) await size(w, h);
      };
      return { send, listen, js, until, go, shot, size, logs, close: () => { ws.close(); return fetch(`http://127.0.0.1:${port}/json/close/${t.id}`).catch(() => {}); } };
    },
    async close() { proc.kill(); await sleep(400); try { rmSync(dir, { recursive: true, force: true }); } catch {} },
  };
}

/** One browser per job, `at` at a time: a tab in the background doesn't paint. */
export async function each(jobs, work, at = 4) {
  const todo = [...jobs]; let bad = 0;
  await Promise.all(Array.from({ length: Math.min(at, todo.length) }, async () => {
    for (let j; (j = todo.shift());) { const b = await browser(); try { await work(await b.page(j), j); } catch (e) { bad++; console.log("FAILED", JSON.stringify(j), e.message); } finally { await b.close(); } }
  }));
  return bad;
}
