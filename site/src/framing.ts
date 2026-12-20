/** The frame page: four corners to drag around one pattern, then [ Find ]. */
import { order, problem, type Corner } from "./frame";
import { esc, photoCredit } from "./html";
import type { Recogniser, Step } from "./recognise";
import { shot, type Shot } from "./shot";

const NAMES = ["Top left", "Top right", "Bottom right", "Bottom left"];
const WHOLE: Corner[] = [[0, 0], [1, 0], [1, 1], [0, 1]];
const LARGER = 2.5;   // how much the magnifier enlarges the photo on screen
const ARROWS: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };

const inside = (v: number): number => Math.min(1, Math.max(0, v));

/** The corners with corner `i` moved by fractions of the photo, and kept on it. */
export const moved = (c: Corner[], i: number, dx: number, dy: number): Corner[] =>
  c.map((p, k) => k === i ? [inside(p[0] + dx), inside(p[1] + dy)] : p);

/** How far it is, in words. */
export function progress(s: Step): string {
  const mb = (bytes: number): number => Math.round(bytes / 1e6);
  return s.stage === "fetch" ? `Getting ready: ${mb(s.done)} of ${mb(s.total)} MB, the first time only`
    : `Looking: ${s.done} of ${s.total} pieces`;
}

/** The page for one photo. `found` is called once its answer is in `mine`, unless another photo took its place. */
export function framingPage(root: HTMLElement, mine: Shot, r: Recogniser, found: () => void): void {
  const { url, w, h, sample } = mine;
  root.innerHTML = `
    <div class="framing">
      <div class="words">
        <h1 tabindex="-1">Frame one pattern</h1>
        <p class="dim">Drag the four corners around one pattern. A few repeats are enough.</p>
      </div>
      <figure class="wall">
        <div class="stage" style="--ratio: ${w / h}">
          <img src="${esc(url)}" alt="${sample ? esc(`A tiled wall: ${sample.place}`) : "Your photo"}" draggable="false">
          <svg viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
            <path class="out"/><path class="line under"/><path class="line"/></svg>
          ${NAMES.map(n => `<button type="button" class="corner" aria-label="${n} corner" aria-describedby="keys"></button>`).join("")}
          <div class="loupe" aria-hidden="true" hidden><img src="${esc(url)}" alt="" draggable="false"></div>
        </div>
        ${sample ? `<figcaption>Photo: ${photoCredit(sample)}</figcaption>` : ""}
      </figure>
      <div class="controls">
        <p class="said" role="status"></p>
        <progress aria-label="Progress" hidden></progress>
        <div class="choices">
          <button type="button" class="main" data-do="find">Find</button>
          <button type="button" data-do="whole">Whole photo</button>
          <a class="button" href="#/">Another photo</a>
        </div>
        <p id="keys" hidden>The arrow keys move it. With Shift, they move it farther.</p>
      </div>
    </div>`;
  const get = <T extends Element>(css: string): T => root.querySelector<T>(css)!;
  const stage = get<HTMLElement>(".stage"), corners = [...root.querySelectorAll<HTMLButtonElement>(".corner")];
  const loupe = get<HTMLElement>(".loupe"), large = get<HTMLImageElement>(".loupe img");
  const said = get<HTMLElement>(".said"), bar = get<HTMLProgressElement>("progress");
  const find = get<HTMLButtonElement>("[data-do=find]"), whole = get<HTMLButtonElement>("[data-do=whole]");
  let step: Step | null = null, looking = false, failed = "";

  /** Everything the page shows follows from the corners, and from how far the search is. */
  const show = () => {
    corners.forEach((b, i) => {
      b.style.left = `${mine.corners[i][0] * 100}%`; b.style.top = `${mine.corners[i][1] * 100}%`; b.disabled = looking;
    });
    const line = `M${order(mine.corners).map(p => p.join(" ")).join("L")}Z`;
    get(".out").setAttribute("d", `M0 0H1V1H0Z${line}`);
    for (const p of root.querySelectorAll(".line")) p.setAttribute("d", line);
    const wrong = problem(mine.corners, w, h), text = looking ? step ? progress(step) : "Getting ready…" : wrong ?? failed;
    if (said.textContent !== text) said.textContent = text;
    said.classList.toggle("error", !looking);
    bar.hidden = !looking;
    if (looking && step) { bar.max = step.total; bar.value = step.done; } else bar.removeAttribute("value");
    find.textContent = failed ? "Try again" : "Find";
    find.disabled = looking || wrong !== null; whole.disabled = looking;
  };
  const place = (c: Corner[]) => { mine.corners = c; failed = ""; show(); };

  /** Corner `i` and its surroundings, larger, in the photo's top corner farther from it: a finger hides the real one. */
  const magnify = (i: number) => {
    const [x, y] = mine.corners[i], W = stage.clientWidth * LARGER, H = stage.clientHeight * LARGER;
    loupe.hidden = false; loupe.classList.toggle("right", x < .5);
    large.style.width = `${W}px`; large.style.height = `${H}px`;
    large.style.transform = `translate(${loupe.clientWidth / 2 - x * W}px, ${loupe.clientHeight / 2 - y * H}px)`;
  };
  corners.forEach((b, i) => {
    let from: { x: number, y: number, at: Corner } | null = null;
    b.addEventListener("pointerdown", e => {
      if (e.button !== 0) return;
      from = { x: e.clientX, y: e.clientY, at: mine.corners[i] };   // a finger rarely lands on the exact point
      b.setPointerCapture(e.pointerId); magnify(i);
    });
    b.addEventListener("pointermove", e => {
      if (!from) return;
      const c = [...mine.corners]; c[i] = from.at;
      place(moved(c, i, (e.clientX - from.x) / stage.clientWidth, (e.clientY - from.y) / stage.clientHeight)); magnify(i);
    });
    for (const end of ["pointerup", "pointercancel"]) b.addEventListener(end, () => { from = null; loupe.hidden = true; });
    b.addEventListener("keydown", e => {
      const way = ARROWS[e.key], far = e.shiftKey ? .05 : .01;
      if (!way) return;
      e.preventDefault();   // or the page scrolls
      place(moved(mine.corners, i, way[0] * far, way[1] * far)); magnify(i);
    });
    b.addEventListener("blur", () => { loupe.hidden = true; });
  });

  whole.addEventListener("click", () => place(WHOLE));
  find.addEventListener("click", async () => {
    looking = true; failed = ""; mine.asked = performance.now();
    if (step && (step.stage === "look" || step.done === step.total)) step = null;   // what it did before
    show();
    try {
      const all = mine.corners.every((p, i) => p[0] === WHOLE[i][0] && p[1] === WHOLE[i][1]);
      const answer = await r.find(all ? null : mine.corners);
      if (shot.now === mine) { mine.answer = answer; found(); }
    } catch (e) { failed = e instanceof Error ? e.message : String(e); }
    looking = false; show();
    if (failed && document.activeElement === document.body) find.focus();   // it lost the focus while it was off
  });
  r.onstep = s => { step = s; if (looking) show(); };
  show();
}
