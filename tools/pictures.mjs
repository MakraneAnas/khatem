/** The site's icons and the picture shown with a link to it, in site/public. Needs Edge, and the library's files.
 *
 *     node tools/pictures.mjs */
import { writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { createServer } from "../site/node_modules/vite/dist/node/index.js";
import { browser } from "./edge.mjs";

const SITE = resolve(import.meta.dirname, "../site"), out = name => resolve(SITE, "public", name);

/** The star the site is named after: two squares, one turned by 45 degrees. */
const star = r => Array.from({ length: 16 }, (_, i) => {
  const a = Math.PI / 8 * i, d = i % 2 ? r * Math.cos(Math.PI / 4) / Math.cos(Math.PI / 8) : r;
  return `${+(32 + d * Math.sin(a)).toFixed(2)},${+(32 - d * Math.cos(a)).toFixed(2)}`;
}).join(" ");
const icon = corner => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="${corner}" fill="#1B2D5C"/>` +
  `<polygon points="${star(25)}" fill="#ECEADB"/><polygon points="${star(15.5)}" fill="#D08A12"/></svg>\n`;
writeFileSync(out("icon.svg"), icon(14));

const edge = await browser();
try {
  for (const [name, side, corner] of [["icon-180.png", 180, 0], ["icon-192.png", 192, 14], ["icon-512.png", 512, 14], ["icon-512-full.png", 512, 0]]) {   // iPhones and some Androids cut the corners themselves
    const p = await edge.page({ w: side, h: side });
    await p.send("Emulation.setDefaultBackgroundColorOverride", { color: { r: 0, g: 0, b: 0, a: 0 } });
    await p.js(`document.body.style.margin = 0; document.body.innerHTML = ${JSON.stringify(icon(corner))}; document.querySelector("svg").style.cssText = "display:block;width:${side}px"; 1`);
    await p.shot(out(name)); await p.close();
  }
  const vite = await createServer({ root: SITE, configFile: resolve(SITE, "vite.config.ts"), logLevel: "error", server: { port: 5199 } });
  await vite.listen();
  const p = await edge.page({ w: 1200, h: 630 });
  await p.go(vite.resolvedUrls.local[0], "document.querySelector('.beside svg') !== null");
  await p.js(`(async () => {
    const drawing = document.querySelector(".beside svg");
    drawing.setAttribute("preserveAspectRatio", "xMidYMid slice");
    document.body.innerHTML = '<div style="display:grid;grid-template-columns:600px 600px;height:630px;overflow:hidden"><div style="padding:64px 40px 40px 64px;display:flex;flex-direction:column">' +
      '<img src="/icon.svg" width="92" height="92" alt=""><p style="margin:26px 0 0;font-size:88px;line-height:1;font-weight:800;letter-spacing:-.03em">Khatem</p>' +
      '<p style="margin:26px 0 0;font-size:34px;line-height:1.3;font-weight:500">Photograph a zellige wall. Find its pattern among 1,335.</p>' +
      '<p style="margin:auto 0 0;font-size:16px;line-height:1.4;color:var(--dim)">Drawing: Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0</p></div><div class="right"></div></div>';
    const right = document.querySelector(".right"); right.append(drawing); drawing.style.cssText = "display:block;width:600px;height:630px;border:0;border-radius:0";
    await document.fonts.ready; await document.querySelector("img").decode(); return 1; })()`);
  await p.shot(out("preview.jpg"));
  await vite.close();
} finally { await edge.close(); }
