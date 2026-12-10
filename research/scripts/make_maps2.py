"""Prepare drawings for fake photos, one at a time (little memory): make_maps2.py <scripts> <tiling> <tables> <out> <MEDWIDE|ALL>

MEDWIDE: every pattern recorded around the Mediterranean: the database's lists for Spain, Morocco, Egypt, Syria and Turkey,
plus Roman, Byzantine, Coptic and medieval Italian sightings, plus Algeria, Tunisia, Lebanon, Palestine, Israel, Jordan, Portugal, Greece, Cyprus.
"""
import glob, json, os, re, sys, time
sys.path.insert(0, sys.argv[1])
import numpy as np, pandas as pd
import tiles, views
root, tab, out, which = sys.argv[2:6]; os.makedirs(out, exist_ok=True); sys.stdout.reconfigure(encoding="utf-8")
have = {os.path.basename(f)[:-4].replace("__", "/"): f for f in glob.glob(f"{root}/pdf/*.pdf")}
if which == "MEDWIDE":
    want = []
    for c in ("MOR", "SPA", "EGY", "SYR", "TUR"): want += re.findall(r"HTML/(data\d+/[A-Za-z0-9_\-]+)\.html", open(f"{root}/area/{c}L.htm", encoding="utf-8", errors="replace").read())
    L = pd.read_csv(f"{tab}/located.csv"); MED = ["Morocco", "Spain", "Portugal", "Algeria", "Tunisia", "Libya", "Egypt", "Palestine, Israel, Jordan", "Lebanon", "Syria", "Turkey", "Cyprus", "Greece", "Balkans", "Italy", "France", "Croatia", "Albania"]
    want += L[(L.culture == "Roman") | (L.region.isin(MED) & (L.culture != "elsewhere"))].id.tolist(); want = list(dict.fromkeys(want))
else: want = sorted(have)
R, n, t0 = views.RES, len(want), time.time()
A = {k: np.lib.format.open_memmap(f"{out}/{k}.npy", "w+", dt, (n, q, q)) for k, dt, q in (("idx", np.uint16, R), ("dist", np.uint8, R), ("room", np.uint16, R // 4))}
ids, tile, group, skip = [], [], [], []
for p in want:
    if p not in have: skip.append((p, "no drawing")); continue
    try: m = views.build_maps(tiles.read_pdf(have[p])[0])
    except Exception as e: skip.append((p, repr(e)[:70])); continue
    if m is None or m["room"].max() < 60: skip.append((p, "too small or not filled")); continue
    k = len(ids)
    for q in A: A[q][k] = m[q]
    ids.append(p); tile.append(m["tile"]); group.append(m["group"].tolist())
for q in A: A[q].flush()
json.dump(dict(ids=ids, tile=tile, group=group, skip=skip), open(f"{out}/meta.json", "w"))
print(f"{len(ids)} drawings ready of {n} in {time.time()-t0:.0f} s; left out {len(skip)}")
for s in skip[:40]: print("  ", *s)
