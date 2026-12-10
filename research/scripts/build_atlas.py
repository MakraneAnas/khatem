"""Make the data files of the Khatem research page.

usage: python -I build_atlas.py <scripts> <scratch root> <page folder>
writes  wall/<block>.webp  (every Mediterranean drawing, 96 px, recoloured)  and  data.js
"""
import hashlib, json, math, os, re, sys

sys.path.insert(0, sys.argv[1])
import cv2
import numpy as np
import pandas as pd
from PIL import Image
import tiles

S, W = sys.argv[2], sys.argv[3]
WALL = len(sys.argv) < 5  # a 4th argument: only rewrite data.js
D, M, root = f"{S}/out/tiling", f"{S}/out/maps_wide", f"{S}/tiling"
os.makedirs(f"{W}/wall", exist_ok=True)
sys.stdout.reconfigure(encoding="utf-8")
p = pd.read_csv(f"{D}/patterns.csv").set_index("id"); L = pd.read_csv(f"{D}/located.csv"); G = json.load(open(f"{D}/groups.json"))
meta = json.load(open(f"{M}/meta.json")); pos = {i: k for k, i in enumerate(meta["ids"])}; room = np.load(f"{M}/room.npy", mmap_mode="r")
hx = lambda s: tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))
COB, CRE, SAF, EME, BRI, INK, TUR = map(hx, ("#1F43A0", "#F3EEDF", "#DDA02B", "#0F6B55", "#A94A2F", "#141F47", "#3AA0A6"))
WAYS = [[COB, CRE, SAF, EME, BRI, INK], [EME, CRE, COB, SAF, INK, TUR], [CRE, COB, EME, INK, SAF, BRI], [INK, TUR, CRE, SAF, COB, BRI], [CRE, EME, SAF, COB, BRI, INK], [TUR, INK, CRE, COB, SAF, BRI], [COB, CRE, EME, INK, SAF, TUR], [BRI, CRE, INK, SAF, EME, COB]]
GROUT = hx("#E9E3D2")


def area(q):
    x, y = q[:, 0], q[:, 1]; return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2


def prepare(i, across):
    """tiles in map pixels, the square window to show, and a colour number per tile"""
    polys, _ = tiles.read_pdf(f"{root}/pdf/{i.replace('/', '__')}.pdf"); P = [np.array(q, float) for _, q in polys]
    a = np.concatenate(P); lo, hi = a.min(0), a.max(0); k = 632 / max(hi - lo); off = (640 - (hi - lo) * k) / 2; P = [(q - lo) * k + off for q in P]
    r = np.array(room[pos[i]]).astype(float); top = r.max(); yy, xx = np.nonzero(r >= .96 * top); j = np.argmin((yy - 80) ** 2 + (xx - 80) ** 2); cy, cx = yy[j] * 4 + 2, xx[j] * 4 + 2
    half = min(.69 * .96 * top, across * meta["tile"][pos[i]] / 2)
    ar = np.array([area(q) for q in P]); key = [tuple(round(v, 2) for v in c) for c, _ in polys]
    if len(set(key)) == 1: key = [(len(q), round(math.log(max(b, 1)) * 2.2)) for q, b in zip(P, ar)]  # one colour in the file: colour by shape
    tot = {}
    for c, b in zip(key, ar): tot[c] = tot.get(c, 0) + b
    rank = {c: n for n, (c, _) in enumerate(sorted(tot.items(), key=lambda t: -t[1]))}
    way = WAYS[int(hashlib.md5(i.encode()).hexdigest(), 16) % len(WAYS)]
    return P, ar, [rank[c] for c in key], (cx, cy, half), way


def thumb(i):
    """the usual window and colours; if that shows almost nothing, darker colours, then a wider window"""
    for across, way in ((6.5, None), (6.5, WAYS[0]), (6.5, WAYS[1]), (12, None), (12, WAYS[0]), (30, None), (30, WAYS[0])):
        im = thumb1(i, across, way)
        if im.mean(2)[3:-3, 3:-3].std() >= 16: break
    return im


def thumb1(i, across, other, cell=96, ss=4):
    P, ar, rk, (cx, cy, h), way = prepare(i, across); way = other or way; Z = cell * ss; k = Z / (2 * h); im = np.full((Z, Z, 3), way[min(len(set(rk)), 5)], np.uint8); q4 = []
    for q, r in zip(P, rk):
        z = (q - [cx - h, cy - h]) * k
        if z[:, 0].max() < 0 or z[:, 1].max() < 0 or z[:, 0].min() > Z or z[:, 1].min() > Z: q4.append(None); continue
        z[:, 1] = Z - z[:, 1]; z = np.round(z * 16).astype(np.int32); q4.append(z); cv2.fillPoly(im, [z], way[r % 6], cv2.LINE_AA, 4)
    w = max(1, int(round(meta["tile"][pos[i]] * k * .045)))
    for z in q4:
        if z is not None: cv2.polylines(im, [z], True, GROUT, w, cv2.LINE_AA, 4)
    return cv2.resize(im, (cell, cell), interpolation=cv2.INTER_AREA)


def vector(i, across, way=None):
    """the same window as one SVG path per colour, in a 1000 x 1000 box"""
    P, ar, rk, (cx, cy, h), w0 = prepare(i, across); way = way or w0; k = 1000 / (2 * h); out = {}
    for q, r in zip(P, rk):
        z = (q - [cx - h, cy - h]) * k
        if z[:, 0].max() < 0 or z[:, 1].max() < 0 or z[:, 0].min() > 1000 or z[:, 1].min() > 1000: continue
        z[:, 1] = 1000 - z[:, 1]; z = np.round(z).astype(int); z = [tuple(v) for n, v in enumerate(z) if n == 0 or tuple(v) != tuple(z[n - 1])]
        if len(z) < 3: continue
        s = f"M{z[0][0]} {z[0][1]}"
        for a, b in zip(z, z[1:]): s += f"l{b[0]-a[0]} {b[1]-a[1]}".replace(" -", "-")
        out.setdefault(r % 6, []).append(s + "z")
    css = lambda c: "#%02x%02x%02x" % c
    return dict(bg=css(way[min(len(set(rk)), 5)]), w=round(meta["tile"][pos[i]] * k * .045, 1), p=[[css(way[r]), "".join(v)] for r, v in sorted(out.items())])


# ---------------------------------------------------------------- the wall
NAMES = ["Roman floors", "Morocco", "Spain", "Syria", "Other shores", "Byzantine, Coptic and medieval Italian", "Egypt", "Turkey", "In several of these"]
stars = {i: json.loads(p.stars[i]) for i in G}


def fam(i):
    s = stars[i]; k = any(a == 8 and b == 90 for a, b in s); n = {a for a, _ in s if a and a >= 5}
    for q, t in enumerate((k, 8 in n, 16 in n, 24 in n, 12 in n, 10 in n, 5 in n, 6 in n, bool(n))):
        if t: return q
    return 9


blocks = []
early = L[L.y0.notna()].groupby("id").y0.min()
for n, name in enumerate(NAMES):
    ids = [i for i, g in G.items() if (g["g"] == [name] if n < 8 else len(g["g"]) > 1)]
    ids.sort(key=lambda i: (fam(i), p.group[i] if isinstance(p.group[i], str) else "zz", -max([a for a, _ in stars[i] if a] or [0]), i))
    cells, rows = [], []
    for i in ids:
        ok = G[i]["ready"]
        if WALL: cells.append(thumb(i) if ok else np.full((96, 96, 3), hx("#D8D3C2"), np.uint8))
        st = sorted({a for a, _ in stars[i] if a and a >= 5}); kh = int(any(a == 8 and b == 90 for a, b in stars[i]))
        t = re.sub(r"\s+", " ", str(p.title[i])).strip()
        rows.append([i, t, st, kh, int(ok), [NAMES.index(g) for g in G[i]["g"]] if n == 8 else 0, int(early[i]) if i in early.index else 0])
    c = 16; r = math.ceil(len(cells) / c); sheet = np.full((r * 96, c * 96, 3), hx("#D8D3C2"), np.uint8)
    for k, im in enumerate(cells): sheet[k // c * 96:k // c * 96 + 96, k % c * 96:k % c * 96 + 96] = im
    f = re.sub(r"[^a-z]+", "-", name.lower()).strip("-")
    if WALL: Image.fromarray(sheet).save(f"{W}/wall/{f}.webp", quality=74, method=6)
    blocks.append(dict(name=name, file=f"wall/{f}.webp", rows=rows)); print(f"{name:40s}{len(ids):4d} patterns, {sum(1 for x in rows if not x[4])} without drawing, {os.path.getsize(f'{W}/wall/{f}.webp')/1e6:.2f} MB", flush=True)

# ---------------------------------------------------------------- coastline (Natural Earth, public domain)
BB = (-34, -4, 112, 76)


def clip(ring):
    for ax, v, keep in ((0, BB[0], 1), (0, BB[2], -1), (1, BB[1], 1), (1, BB[3], -1)):
        out = []
        for a, b in zip(ring, ring[1:] + ring[:1]):
            ia, ib = (a[ax] - v) * keep >= 0, (b[ax] - v) * keep >= 0
            if ia: out.append(a)
            if ia != ib: t = (v - a[ax]) / (b[ax] - a[ax]); out.append([a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])])
        ring = out
        if not ring: return []
    return ring


land = []
for f in json.load(open(f"{S}/geo/ne_50m_land.geojson"))["features"]:
    g = f["geometry"]; PS = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    for poly in PS:
        for ring in poly:
            r = clip([list(v[:2]) for v in ring[:-1]])
            if len(r) < 3: continue
            a = np.array(r, np.float32)
            if area(a.astype(float)) < .02: continue
            s = cv2.approxPolyDP((a * 1000).astype(np.int32)[:, None], 38, True)[:, 0]
            if len(s) >= 3: land.append([int(round(v / 10)) for q in s for v in q])
print("coast:", len(land), "rings,", sum(len(r) for r in land) // 2, "points")

J = json.load(open(f"{S}/scripts/journeys.json", encoding="utf-8"))
for j in J["patterns"]:
    if j.get("id"): j["draw"] = vector(j["id"], j.get("across", 8), [hx(c) for c in j["way"]] if j.get("way") else None)
fam_t = pd.read_csv(f"{D}/families.csv", index_col=0)
data = dict(blocks=blocks, land=land, cities=J["cities"], journeys=J["patterns"], families=dict(cols=list(fam_t.columns), rows=[[i, *map(int, r)] for i, r in zip(fam_t.index, fam_t.to_numpy())]))
t = json.dumps(data, ensure_ascii=False, separators=(",", ":")); open(f"{W}/data.js", "w", encoding="utf-8", newline="\n").write("const DATA=" + t + ";\n")
print("data.js", round(len(t.encode()) / 1e3), "KB")
