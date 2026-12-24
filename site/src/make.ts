/** Make it: the drawing with its colours, to change, and its files, to keep. */
import { paint, repeats, svg, view, type Pattern } from "./draw";
import { MAX_TILES, download, exportName, exportSvg, tileCount } from "./export";
import { MAX_PIECES, glb } from "./glb";
import { count, esc } from "./html";
import { laserSvg } from "./laser";
import { levels, thin } from "./pieces";
import { area } from "./shapes";

/** Colours of glazed tiles, to choose from in one tap. */
export const GLAZES: [string, string][] = [["White", "#f3f0e6"], ["Sand", "#d9c49a"], ["Honey", "#d2921f"], ["Rust", "#9a4a1f"],
  ["Red", "#a52a2a"], ["Aubergine", "#4b2742"], ["Cobalt", "#1c2f7c"], ["Sky blue", "#7fb2d0"], ["Turquoise", "#2a8f95"],
  ["Green", "#0f6b4f"], ["Olive", "#73803a"], ["Black", "#1b1b1f"]];

/** One of the pattern's colours, or its background. */
type Which = number | "ground";
const chosen = new Map<string, Map<Which, string>>();   // by pattern, until the page is closed

/** Gives one of the pattern's colours another value. With null it goes back to the catalogue's, and "all" does so for all. */
export function choose(p: Pattern, which: Which | "all", colour: string | null): void {
  const mine = chosen.get(p.id) ?? new Map<Which, string>();
  chosen.set(p.id, mine);
  if (which === "all") mine.clear(); else if (colour === null) mine.delete(which); else mine.set(which, colour);
}

/** The pattern in the colours chosen on this visit. */
export function recoloured(p: Pattern): Pattern {
  const mine = chosen.get(p.id);
  if (!mine?.size) return p;
  const ground = mine.get("ground");
  return { ...p, groups: p.groups.map((g, i) => mine.get(i) ?? g), ...(ground ? { ground } : {}) };
}

/** Whether the background shows: around a drawing that doesn't repeat, or between the tiles, as strapwork does. */
export function gaps(p: Pattern): boolean {
  if (!repeats(p)) return true;
  const [a, b] = p.cell;
  return p.tiles.reduce((s, t) => s + Math.abs(area(t.pts)), 0) < .998 * Math.abs(a[0] * b[1] - a[1] * b[0]);
}

/** Fills the page's workbench for one pattern. */
export function workbench(root: HTMLElement, p: Pattern): void {
  const open = gaps(p);
  /** The page's own background is white, and a colour like the others where it shows. A file has none until it's chosen. */
  const shown = (): Pattern => { const q = recoloured(p); return open ? { ground: "#ffffff", ...q } : q; };
  const { box, cell } = view(p);
  root.innerHTML = `
    <div class="studio">
      <figure class="drawing" style="--ratio: ${box.w / box.h}">${svg(shown(), box, cell)}
        <figcaption>${repeats(p) ? "Repeated to fill the frame." : "Shown as drawn: this drawing doesn't repeat."} Tap a tile to change its colour.</figcaption></figure>
      <div class="colours">
        <fieldset><legend>Colour to change</legend>
          <div class="swatches">${p.groups.map((_, i) => `<input type="radio" name="which" value="${i}">`).join("")}
            ${open ? `<label><input type="radio" name="which" value="ground" aria-label="Background">Background</label>` : ""}</div></fieldset>
        <fieldset><legend>New colour</legend>
          <div class="glazes">${GLAZES.map(([name, colour]) => `<button type="button" style="--c: ${colour}" title="${esc(name)}" aria-label="${esc(name)}"></button>`).join("")}
            <label class="any"><input type="color">Any colour</label>
            <button type="button" class="reset">As in the catalogue</button></div></fieldset>
      </div>
    </div>
    <h2>Make it</h2>
    <form class="export" novalidate>
      <label>Width (cm) <input name="w" type="number" min="1" step="any" value="30"></label>
      <label>Height (cm) <input name="h" type="number" min="1" step="any" value="20"></label>
      ${repeats(p) ? `<label>Repeat size (cm) <input name="c" type="number" min="0.1" step="any" value="10"></label>` : ""}
      <details><summary>Joint, kerf and thickness</summary>
        <label>Joint (mm) <input name="joint" type="number" min="0" step="any" value="1"></label>
        <label>Kerf (mm) <input name="kerf" type="number" min="0" step="any" value="0.15"></label>
        <label>Thickness (mm) <input name="thick" type="number" min="0.1" step="any" value="5"></label>
        <label class="check"><input name="engrave" type="checkbox"> For the laser: add a base board, with the joints engraved on it</label>
        <p class="hint">The joint is the gap between two pieces. The kerf is the width that the laser burns away: ask the workshop. The thickness is for Blender.</p>
      </details>
      <dl class="files">
        <dt><button name="svg">SVG</button></dt><dd>The drawing in its colours, to print or to edit.</dd>
        <dt><button name="laser">Laser SVG</button></dt><dd>A closed path for each piece and a layer for each colour, in millimetres.</dd>
        <dt><button name="glb">Blender file</button></dt><dd>Each tile a solid piece with its glaze, as a .glb.</dd>
      </dl>
      <p class="hint" role="status"></p>
    </form>`;
  colourPanel(root.querySelector(".studio")!, p, shown);
  exportPanel(root.querySelector("form")!, p);
}

/** Pick a colour of the pattern, by its swatch or by a tile, then give it another: the drawing follows at once. */
function colourPanel(root: HTMLElement, p: Pattern, shown: () => Pattern): void {
  const picks = [...root.querySelectorAll<HTMLInputElement>("[name=which]")], any = root.querySelector<HTMLInputElement>("[type=color]")!;
  const reset = root.querySelector<HTMLButtonElement>(".reset")!, drawing = root.querySelector(".drawing")!;
  const which = (): Which => { const v = picks.find(b => b.checked)!.value; return v === "ground" ? v : Number(v); };
  const show = () => {
    const now = shown(), colour = (v: string): string => v === "ground" ? now.ground! : now.groups[Number(v)];
    for (const b of picks) {
      const c = colour(b.value), name = GLAZES.find(g => g[1] === c)?.[0] ?? c;
      b.style.setProperty("--c", c);
      b.title = b.value === "ground" ? `Background: ${name}` : `Colour ${Number(b.value) + 1} of ${p.groups.length}: ${name}`;
      b.setAttribute("aria-label", b.title);
    }
    any.value = colour(String(which()));
    reset.disabled = recoloured(p) === p;
    paint(drawing, now);
  };
  const change = (colour: string) => { choose(p, which(), colour); show(); };
  root.querySelectorAll<HTMLButtonElement>(".glazes [style]").forEach((b, i) => b.addEventListener("click", () => change(GLAZES[i][1])));
  any.addEventListener("input", () => change(any.value));
  reset.addEventListener("click", () => { choose(p, "all", null); show(); });
  for (const b of picks) b.addEventListener("change", show);
  drawing.addEventListener("click", e => {
    const pick = picks.find(b => b.value === (e.target as Element).closest("[data-g]")?.getAttribute("data-g"));
    if (pick) { pick.checked = true; pick.scrollIntoView({ block: "nearest", inline: "nearest" }); show(); }
  });
  picks[0].checked = true;
  show();
}

/** The sizes and the three files: they are made and saved in the browser. */
function exportPanel(form: HTMLFormElement, p: Pattern): void {
  const hint = form.querySelector<HTMLElement>("[role=status]")!, buttons = [...form.querySelectorAll("button")];
  const field = (name: string) => form.querySelector<HTMLInputElement>(`[name=${name}]`);
  const v = (name: string): number => { const f = field(name); return f ? f.value.trim() === "" ? NaN : Number(f.value) : .1; };   // no repeat size: any will do
  const size = () => ({ widthMm: 10 * v("w"), heightMm: 10 * v("h"), cellMm: 10 * v("c"), jointMm: v("joint"), kerfMm: v("kerf"), thickMm: v("thick"), engrave: field("engrave")!.checked });
  const most = (button: string): number => button === "glb" ? MAX_PIECES : MAX_TILES;
  let later = 0;
  const check = () => {
    clearTimeout(later);
    try {
      const o = size(), { n, about } = tileCount(p, o), many = `This would hold ${about ? "about " : ""}${count(n)} tiles`;
      for (const b of buttons) b.disabled = n > most(b.name);
      hint.textContent = n > MAX_TILES ? `${many}, over the ${count(MAX_TILES)} a file may hold: make the tiles bigger or the rectangle smaller.`
        : `${count(n)} tiles${repeats(p) ? "" : ", the drawing fitted into the rectangle"}. Each file carries the credit and the licence.`
          + (n > MAX_PIECES ? ` That is over the ${count(MAX_PIECES)} that a Blender file may hold.` : "");
      if (n <= MAX_TILES && o.jointMm > 0) later = window.setTimeout(() => {   // it looks at every tile, so not at every key
        const share = thin(p, o, o.jointMm);
        if (share) hint.textContent += ` ${Math.max(1, Math.round(100 * share))}% of the shapes are thinner than the joint, and the laser and Blender files leave them out${repeats(p) ? ": a bigger repeat keeps them" : ""}.`;
      }, 300);
    } catch (e) { for (const b of buttons) b.disabled = true; hint.textContent = e instanceof Error ? e.message : String(e); }
  };
  const make: Record<string, () => string> = {
    svg: () => { download(exportName(p.id), exportSvg(recoloured(p), size()), "image/svg+xml"); return exportName(p.id); },
    laser: () => {
      const { text, cut, lost } = laserSvg(recoloured(p), size()), name = exportName(p.id, "-laser.svg");
      download(name, text, "image/svg+xml");
      return `${name}: ${pieces(cut, lost)}${levels(p).some(l => l) ? ". In this drawing some tiles lie on others: glue those on top" : ""}`;
    },
    glb: () => {
      const { file, pieces: n, lost } = glb(recoloured(p), size()), name = exportName(p.id, ".glb");
      download(name, file, "model/gltf-binary");
      return `${name}: ${pieces(n, lost)}. In Blender: File, Import, glTF 2.0`;
    },
  };
  const pieces = (n: number, lost: number): string => `${count(n)} pieces${lost ? `, and ${count(lost)} left out, thinner than the joint` : ""}`;
  form.addEventListener("input", check);
  form.addEventListener("submit", async e => {
    e.preventDefault();
    clearTimeout(later);
    const what = (e.submitter as HTMLButtonElement | null)?.name || "svg";
    hint.textContent = "Making the file…";
    await new Promise(done => setTimeout(done, 30));   // a big one takes a few seconds: let the words show first
    try { hint.textContent = `Saved ${make[what]()}.`; } catch (err) { hint.textContent = err instanceof Error ? err.message : String(err); }
  });
  check();
}
