import { createHash } from "node:crypto";
import { appendFileSync, existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { resolve } from "node:path";
import { gzipSync } from "node:zlib";
import { defineConfig, type Plugin } from "vite";

const HERE = import.meta.dirname;
// With these two headers a page may share memory between threads, and the runtime uses four on the processor, not one.
const ISOLATED = { "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Embedder-Policy": "require-corp" };

/** ONNX Runtime Web's files, at ort/: its two scripts untouched, and its .wasm gzipped as runtime.bin (29 MB to 7),
 * so that any plain file server sends it small. Nothing to copy by hand. */
function runtime(): Plugin {
  const dist = resolve(HERE, "node_modules/onnxruntime-web/dist"), wasm = resolve(dist, "ort-wasm-simd-threaded.asyncify.wasm");
  const scripts = ["ort.webgpu.min.mjs", "ort-wasm-simd-threaded.asyncify.mjs"];
  let packed: Buffer | undefined;
  const read = (name: string): Buffer | null => name === "runtime.bin" ? packed ??= gzipSync(readFileSync(wasm), { level: 9 })
    : scripts.includes(name) ? readFileSync(resolve(dist, name)) : null;
  return {
    name: "khatem-runtime",
    configureServer(server) {
      server.middlewares.use("/ort", (req, res, next) => {
        const name = (req.url ?? "").split("?")[0].slice(1), body = read(name);
        if (!body) return next();
        for (const [k, v] of Object.entries(ISOLATED)) res.setHeader(k, v);   // the runtime's threads load their script here
        res.setHeader("Content-Type", name.endsWith(".mjs") ? "text/javascript" : "application/octet-stream");
        res.end(body);
      });
    },
    generateBundle() {
      for (const name of [...scripts, "runtime.bin"]) this.emitFile({ type: "asset", fileName: `ort/${name}`, source: read(name)! });
    },
  };
}

/** What the Python side writes in public/: a file of each folder, and its command. */
const DATA = { "library/patterns.bin": "khatem.library pack", "model/model.json": "khatem.phone export", "samples/samples.json": "khatem.phone samples",
  "results/results.json": "khatem.results" };

const LINKED = "preview.jpg";   // shown with a link to the site, and never on it

/** sw.js, told what this build is made of: the files to keep at once, and a name for each cache, made from what it holds.
 * So a new network replaces the network, and nothing else. */
function offline(): Plugin {
  type File = [name: string, data: string | Uint8Array];
  const inFolder = (folder: string): File[] => {
    const at = resolve(HERE, "public", folder);
    return (existsSync(at) ? readdirSync(at, { recursive: true, encoding: "utf-8" }) : []).filter(f => statSync(resolve(at, f)).isFile())
      .map(f => [`${folder}/${f.replaceAll("\\", "/")}`, readFileSync(resolve(at, f))]);
  };
  const stamp = (files: File[]): string => {
    const h = createHash("sha256");
    for (const [name, data] of files.sort((a, b) => a[0] < b[0] ? -1 : 1)) h.update(name).update(data);
    return h.digest("hex").slice(0, 8);
  };
  return {
    name: "khatem-offline", apply: "build", enforce: "post",
    generateBundle(_, bundle) {
      for (const [f, command] of Object.entries(DATA)) if (!existsSync(resolve(HERE, "public", f)))
        this.warn(`public/${f} is missing. Unzip site-data.zip in site/public (see README.md), or run python -m ${command}. Then build again.`);
      const built = Object.values(bundle).map((f): File => [f.fileName, f.type === "chunk" ? f.code : f.source]);
      const beside = readdirSync(resolve(HERE, "public"), { withFileTypes: true }).filter(f => f.isFile() && f.name !== LINKED && !f.name.startsWith("."))
        .map((f): File => [f.name, readFileSync(resolve(HERE, "public", f.name))]);   // the icons and the manifest
      const ort = ([name]: File): boolean => name.startsWith("ort/");
      const files = { site: [...built.filter(f => !ort(f)), ...beside], ort: built.filter(ort), model: inFolder("model"), library: inFolder("library"), samples: inFolder("samples"), results: inFolder("results") };
      const names = Object.fromEntries(Object.entries(files).map(([kind, some]) => [kind, `${kind}-${stamp(some)}`]));
      const first = { site: files.site.map(([f]) => f === "index.html" ? "./" : f), samples: files.samples.map(([f]) => f).filter(f => !f.endsWith(".jpg")) };
      this.emitFile({ type: "asset", fileName: "sw.js", source: readFileSync(resolve(HERE, "src/sw.js"), "utf-8")
        .replace("__NAMES__", () => JSON.stringify(names)).replace("__FIRST__", () => JSON.stringify(first)) });
    },
  };
}

/** For the browser check, in development only: the photos already on disk, Python's answers, and a place for a phone's
 * results, so nobody types them. No photo is ever sent here. */
function checkFiles(): Plugin {
  const types: Record<string, string> = { jpg: "image/jpeg", png: "image/png", json: "application/json" };
  return {
    name: "khatem-check", apply: "serve",
    configureServer(server) {
      server.middlewares.use("/check-files", (req, res) => {
        const path = (req.url ?? "").split("?")[0];
        if (req.method === "POST" && path === "/report") {
          let text = "";
          req.on("data", d => { text += d; if (text.length > 200_000) req.destroy(); });
          req.on("end", () => {
            try { appendFileSync(resolve(HERE, "../runs/phone/reports.jsonl"), JSON.stringify(JSON.parse(text)) + "\n"); res.end("ok"); }
            catch { res.statusCode = 400; res.end("not a report"); }
          });
          return;
        }
        const m = /^\/(?:photos\/(raw\/[\w-]+\.(?:jpg|png))|phone\/([\w-]+\.(?:json|jpg)))$/.exec(path);
        const file = m ? resolve(HERE, m[1] ? "../data/photos" : "../runs/phone", m[1] ?? m[2]) : "";
        if (!m || !existsSync(file)) { res.statusCode = 404; res.end("no such file"); return; }
        res.setHeader("Content-Type", types[file.split(".").at(-1)!]);
        res.end(readFileSync(file));
      });
    },
  };
}

export default defineConfig({
  base: "./",   // the built site works from any folder of a file server
  plugins: [runtime(), checkFiles(), offline()],
  worker: { format: "es" },
  server: { headers: ISOLATED },
  preview: { headers: {} },   // or Vite copies the server's: on the built site the service worker adds them
});
