"""How many real patterns can the three-grid generator draw?

usage: python -I match_generator.py <scripts folder> <tiling folder> <out folder>

For every contact angle (0.5 degree steps) on each grid, list the tile shapes of the generated pattern.
A real pattern counts as drawn when its tile shapes are exactly the same set.
"""
import csv, glob, json, math, os, sys, time

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, sys.argv[1])
import tiles

root, out = sys.argv[2], sys.argv[3]
S3 = math.sqrt(3)


def regular(n, cx, cy, normal0, edge=1.0):
    R = edge / (2 * math.sin(math.pi / n)); a0 = normal0 - math.pi / n
    return dict(n=n, c=(cx, cy), v=[(cx + R * math.cos(a0 + 2 * math.pi * i / n), cy + R * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)])


def tiling(kind, ext):
    o = []
    if kind == "4.8.8":
        L = 1 + math.sqrt(2); k = int(ext / L) + 2
        for i in range(-k, k + 1):
            for j in range(-k, k + 1):
                o.append(regular(8, i * L, j * L, 0)); o.append(regular(4, (i + .5) * L, (j + .5) * L, math.pi / 4))
    else:
        a = (2 + S3) / 2; d = 2 * a if kind == "3.12.12" else 2 * a + 1
        v1, v2 = (d, 0), (d / 2, d * S3 / 2); k = int(ext / (d * .8)) + 3
        for i in range(-k, k + 1):
            for j in range(-k, k + 1):
                x, y = i * v1[0] + j * v2[0], i * v1[1] + j * v2[1]
                if abs(x) > ext + d or abs(y) > ext + d: continue
                o.append(regular(12, x, y, 0)); cx, cy = (v1[0] + v2[0]) / 3, (v1[1] + v2[1]) / 3
                if kind == "3.12.12":
                    o.append(regular(3, x + cx, y + cy, math.pi / 2)); o.append(regular(3, x + 2 * cx, y + 2 * cy, -math.pi / 2))
                else:
                    o.append(regular(6, x + cx, y + cy, math.pi / 6)); o.append(regular(6, x + 2 * cx, y + 2 * cy, math.pi / 6))
                    for ang, (mx, my) in ((0, (v1[0] / 2, v1[1] / 2)), (math.pi / 3, (v2[0] / 2, v2[1] / 2)), (2 * math.pi / 3, ((v2[0] - v1[0]) / 2, (v2[1] - v1[1]) / 2))):
                        o.append(regular(4, x + mx, y + my, ang))
    return o


def pieces(kind, theta, ext):
    stars, around = [], {}
    for p in tiling(kind, ext):
        n, V, (cx, cy) = p["n"], p["v"], p["c"]
        M = [((V[i][0] + V[(i + 1) % n][0]) / 2, (V[i][1] + V[(i + 1) % n][1]) / 2) for i in range(n)]
        ap = math.hypot(M[0][0] - cx, M[0][1] - cy); g = math.pi / n
        r = ap * math.cos(theta) / math.cos(theta - g) if abs(math.cos(theta - g)) > 1e-6 else 0
        P = []
        for i in range(n):
            vx, vy = V[(i + 1) % n]; l = math.hypot(vx - cx, vy - cy); P.append((cx + (vx - cx) / l * r, cy + (vy - cy) / l * r))
        star = []
        for i in range(n): star += [M[i], P[i]]
        stars.append((star, (cx, cy)))
        for i in range(n):
            v = V[(i + 1) % n]; around.setdefault((round(v[0], 3), round(v[1], 3)), []).extend([M[i], P[i], M[(i + 1) % n]])
    back = []
    for (vx, vy), pts in around.items():
        u = {(round(q[0], 3), round(q[1], 3)): q for q in pts}
        back.append((sorted(u.values(), key=lambda q: math.atan2(q[1] - vy, q[0] - vx)), (vx, vy)))
    return [p for p, c in stars + back if math.hypot(*c) < ext * .55]


t0 = time.time(); gen = []
for kind in ("4.8.8", "3.12.12", "4.6.12"):
    for k in range(10, 177):
        th = k / 2
        gen.append((kind, th, tiles.classes(pieces(kind, math.radians(th), 14.0))))
print(len(gen), "generated patterns in", round(time.time() - t0), "s", flush=True)
print("check: khatem and cross =", [(c["n"], c["count"]) for k, th, cl in gen if k == "4.8.8" and th == 45 for c in cl])

names = {r["id"]: r for r in csv.DictReader(open(f"{out}/patterns.csv", encoding="utf-8"))}
rows, bad, t0 = [], [], time.time()
for f in sorted(glob.glob(f"{root}/pdf/*.pdf")):
    pid = os.path.basename(f)[:-4].replace("__", "/")
    try:
        polys, curved = tiles.read_pdf(f)
        cl = tiles.classes([p for _, p in polys], .01)
    except Exception as e:
        bad.append((pid, repr(e)[:80])); continue
    hit = []
    if cl and len(cl) <= 6:
        for kind, th, g in gen:
            if tiles.same_set(cl, g, lengths=False, sizes=False):
                hit.append((kind, th, tiles.same_set(cl, g, lengths=True, sizes=True)))
    rows.append(dict(id=pid, tiles=len(polys), colours=len({c for c, _ in polys}), shapes=len(cl), curved=int(curved), hits=json.dumps(hit)))
with open(f"{out}/geometry.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
print(len(rows), "drawings read in", round(time.time() - t0), "s,", len(bad), "failed", bad[:5])
print("no tiles found:", sum(r["tiles"] == 0 for r in rows), " curved:", sum(r["curved"] for r in rows))
h = [r for r in rows if r["hits"] != "[]"]
print("drawn by the generator (same tile angles):", len(h), "of", len(rows), "; also same proportions:", sum(any(x[2] for x in json.loads(r["hits"])) for r in h))
for r in h[:40]:
    hs = json.loads(r["hits"]); print("  ", r["id"], names.get(r["id"], {}).get("title", "")[:48], "|", hs[0][0], "angles", sorted({x[1] for x in hs})[:3], "same proportions" if any(x[2] for x in hs) else "other proportions")
