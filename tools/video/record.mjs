/** The video: the real app at a phone's size, in real time, then the file it exported, rendered by Blender.
 *
 *     npm --prefix site run build
 *     node tools/video/record.mjs out          about 80 s
 *
 * It writes out/khatem.mp4, four of its moments side by side in out/steps.jpg, the exported file, and its two renders.
 *
 * Needs Microsoft Edge, ffmpeg, and Blender 4.2 or later: its path goes in BLENDER. */
import { spawn, spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { preview } from "../../site/node_modules/vite/dist/node/index.js";
import { browser, sleep } from "../edge.mjs";

const HERE = import.meta.dirname, ROOT = resolve(HERE, "../.."), OUT = resolve(process.argv[2] ?? "video");
const BLENDER = process.env.BLENDER ?? "C:/Program Files/Blender Foundation/Blender 5.1/blender.exe", FPS = 30;
const SITE = /^VITE_SITE=https:\/\/(.+?)\/?\s*$/m.exec(readFileSync(resolve(ROOT, "site/.env"), "utf-8"))[1];
const STEPS = ["frame", "matches", "passport", "colours"];   // the moments in steps.jpg
const SAMPLE = 3, CORNER = "#photo .corner:nth-of-type(3)";   // Home's third photo, and the corner to move
const samples = JSON.parse(readFileSync(resolve(ROOT, "site/dist/samples/samples.json"), "utf-8"));   // Home shows them all
const PHOTOS = [...samples.splice(SAMPLE - 1, 1), ...samples].map(s => `${s.place}, by ${s.author}, ${s.licence}`).join("; ");
const CREDITS = `Photos on Wikimedia Commons: ${PHOTOS}.<br>Drawings and records: Tiling Database, Brian Wichmann, MIT Libraries ` +
  "and Aga Khan Documentation Center, CC BY-NC-SA 2.0. Recoloured here.";

rmSync(resolve(OUT, "download"), { recursive: true, force: true }); mkdirSync(resolve(OUT, "download"), { recursive: true });
const files = { "/": [resolve(HERE, "stage.html"), "text/html"], "/font.woff2": [resolve(ROOT, "site/node_modules/@fontsource-variable/bricolage-grotesque/files/bricolage-grotesque-latin-wght-normal.woff2"), "font/woff2"],
  "/front.jpg": [resolve(OUT, "front.jpg"), "image/jpeg"], "/close.jpg": [resolve(OUT, "close.jpg"), "image/jpeg"] };
const server = await preview({ root: resolve(ROOT, "site"), configFile: resolve(ROOT, "site/vite.config.ts"), logLevel: "error", preview: { port: 5197 }, plugins: [{ name: "stage", configurePreviewServer(s) {
  s.middlewares.use("/stage", (req, res, next) => { const f = files[(req.url ?? "/").split("?")[0]]; if (!f) return next(); res.setHeader("Content-Type", f[1]); res.end(readFileSync(f[0])); }); } }] });
const edge = await browser(["--force-device-scale-factor=2", "--enable-unsafe-webgpu", "--enable-features=Vulkan"]);

/** The exported file, rendered upright to front.jpg or close.jpg. */
const render = view => new Promise((ok, no) => {
  const blender = spawn(BLENDER, ["-b", "--factory-startup", "-P", resolve(ROOT, "tools/render.py"), "--", resolve(OUT, "pattern.glb"), resolve(OUT, view + ".jpg"), "--view", view, "--size", "1080x1920", "--samples", "64"]);
  let said = ""; for (const s of [blender.stdout, blender.stderr]) s.on("data", d => said += d);
  blender.on("error", no); blender.on("close", () => / tiles, /.test(said) ? ok() : no(new Error("Blender made no picture:\n" + said)));
});

/** ffmpeg gets a picture 30 times a second: the last one the browser painted by then. */
function film(page, file) {
  const ffmpeg = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-r", String(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "28",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart", file], { stdio: ["pipe", "inherit", "inherit"] }), done = new Promise(ok => ffmpeg.on("close", ok));
  let held = null, tick = 0, n = 0;
  const until = t => { while (held && tick < t) { ffmpeg.stdin.write(held); tick += 1 / FPS; n++; } };
  page.listen("Page.screencastFrame", e => {
    page.send("Page.screencastFrameAck", { sessionId: e.sessionId });
    if (held) until(e.metadata.timestamp); else tick = e.metadata.timestamp;
    held = Buffer.from(e.data, "base64");
  });
  return {
    start: () => page.send("Page.startScreencast", { format: "jpeg", quality: 92, everyNthFrame: 1 }),
    still: name => writeFileSync(resolve(OUT, name + ".jpg"), held),
    async pause() { await page.send("Page.stopScreencast"); until(Date.now() / 1000); held = null; },
    async end() { ffmpeg.stdin.end(); await done; return n / FPS; },
  };
}

try {
  const p = await edge.page({ w: 540, h: 960, dpr: 2, mobile: true });
  await p.send("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: resolve(OUT, "download") });
  await p.go(server.resolvedUrls.local[0] + "stage/", "stage && document.querySelector('iframe').contentDocument.querySelectorAll('#home .samples img').length > 0"); await sleep(1200);
  const app = "document.querySelector('iframe').contentWindow", js = code => p.js(code), say = (text, over) => js(`stage.say(${JSON.stringify(text)}, ${!!over})`);
  const there = (css, more = "true") => p.until(`(d => d.querySelector(${JSON.stringify(css)}) && (${more}))(${app}.document)`, 12000).catch(async e => { await p.shot(resolve(OUT, "failed.png")); throw e; });
  const touch = (type, x, y) => p.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
  const tap = async (css, ms = 520) => {
    const [x, y] = await js(`stage.where(${JSON.stringify(css)})`); await js(`stage.move(${x}, ${y}, ${ms})`);
    await js("stage.press(true)"); await touch("touchStart", x, y); await sleep(120); await touch("touchEnd"); await js("stage.press(false)");
  };
  const drag = async (css, path, ms) => {   // through each place in turn, given from where it starts
    const [x, y] = await js(`stage.where(${JSON.stringify(css)})`); await js(`stage.move(${x}, ${y}, 600)`); await js("stage.press(true)"); await touch("touchStart", x, y);
    let [a, b] = [x, y];
    for (const [dx, dy] of path) { const steps = Math.round(ms / 25);
      for (let i = 1; i <= steps; i++) { const t = i / steps, k = t < .5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2, X = a + (x + dx - a) * k, Y = b + (y + dy - b) * k; await touch("touchMove", X, Y); await js(`stage.put(${X}, ${Y})`); await sleep(10); }
      [a, b] = [x + dx, y + dy]; await sleep(250); }
    await touch("touchEnd"); await js("stage.press(false)");
  };
  const type = async (css, text) => { await tap(css, 420); await js(`${app}.document.activeElement.select()`); await sleep(120); for (const c of text) { await p.send("Input.insertText", { text: c }); await sleep(110); } };

  const reel = film(p, resolve(OUT, "khatem.mp4")); await reel.start();
  await say("Which pattern is on this wall?"); await sleep(1300);
  await js("stage.scroll('#home h2', 14, 1100)"); await sleep(250); await tap(`#home .samples li:nth-child(${SAMPLE}) button`, 650);
  await there("#photo .corner", `${app}.location.hash === '#/photo'`); await say("Frame it with four corners"); await sleep(700);
  await drag(CORNER, [[-48, -70], [0, 0]], 650); await sleep(850); reel.still("frame");
  await say("Khatem looks for it among 1,335 patterns, in the browser"); await tap("#photo [data-do=find]");
  await there("#matches .cards a svg", `${app}.location.hash === '#/matches'`); await sleep(500); await say("The closest ones, best first"); await sleep(1300);
  await js("stage.scroll('#matches .cards', 300, 1000)"); await sleep(1500); reel.still("matches"); await tap("#matches .cards li:first-child a", 600);
  await there("#pattern .workbench svg"); await say("Its exact drawing"); await sleep(1700);
  await say("Where else it was recorded, and when"); await js("stage.scroll('#pattern .passport', 16, 1300)"); await sleep(3200); reel.still("passport");
  await say("Change its colours"); await js("stage.scroll('#pattern .workbench', 60, 1100)"); await sleep(300);
  await tap("#pattern .swatches input:nth-of-type(1)", 600); await sleep(250); await tap("#pattern .glazes [title=Honey]", 500); await sleep(700);
  await tap("#pattern .swatches input:nth-of-type(3)", 500); await sleep(200); await tap("#pattern .glazes [title=Turquoise]", 450); await sleep(1200); reel.still("colours");
  await say("A file for the laser cutter, or for Blender"); await js("stage.scroll('#pattern form.export', 60, 1000)"); await sleep(250);
  await type("#pattern [name=w]", "20"); await type("#pattern [name=h]", "30"); await sleep(300); await tap("#pattern [name=glb]", 700); await sleep(1500);
  await reel.pause();

  const made = readdirSync(resolve(OUT, "download")).filter(f => f.endsWith(".glb")); if (made.length !== 1) throw new Error("the app exported " + made.length + " files");
  renameSync(resolve(OUT, "download", made[0]), resolve(OUT, "pattern.glb")); console.log("exported", made[0]);
  await Promise.all(["front", "close"].map(render));

  await js("fetch('front.jpg').then(r => r.blob()).then(() => 1)"); await reel.start();
  await say("The same file, rendered in Blender", true); await js("stage.show('#front', 'front.jpg')"); await sleep(4300);
  await js("stage.show('#close', 'close.jpg')"); await sleep(4300);
  await js(`stage.end(${JSON.stringify(SITE)}, ${JSON.stringify(CREDITS)})`); await sleep(5200);
  await reel.pause(); console.log("khatem.mp4:", (await reel.end()).toFixed(1), "s", p.logs.join(" | ") || "no errors");

  const phone = STEPS.map((_, i) => `[${i}]crop=820:1684:130:208[p${i}]`).join(";"), row = STEPS.map((_, i) => `[p${i}]`).join("");
  spawnSync("ffmpeg", ["-y", "-loglevel", "error", ...STEPS.flatMap(s => ["-i", resolve(OUT, s + ".jpg")]), "-filter_complex", `${phone};${row}hstack=${STEPS.length},scale=1640:-2`, "-q:v", "3", resolve(OUT, "steps.jpg")], { stdio: "inherit" });
  for (const s of STEPS) rmSync(resolve(OUT, s + ".jpg"));
} finally { await edge.close(); await server.close(); rmSync(resolve(OUT, "download"), { recursive: true, force: true }); }
process.exit(0);
