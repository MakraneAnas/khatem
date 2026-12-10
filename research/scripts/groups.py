"""Where was each Mediterranean pattern recorded? groups.py <tiling> <tables> <maps folder> -> groups.json"""
import json, re, sys
from collections import Counter
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
root, D, M = sys.argv[1:4]
L = pd.read_csv(f"{D}/located.csv"); p = pd.read_csv(f"{D}/patterns.csv").set_index("id"); meta = json.load(open(f"{M}/meta.json")); ready = set(meta["ids"]); allids = ready | {s[0] for s in meta["skip"]}
where = {i: set() for i in allids}
for c, n in (("MOR", "Morocco"), ("SPA", "Spain"), ("EGY", "Egypt"), ("SYR", "Syria"), ("TUR", "Turkey")):
    for i in re.findall(r"HTML/(data\d+/[A-Za-z0-9_\-]+)\.html", open(f"{root}/area/{c}L.htm", encoding="utf-8", errors="replace").read()): where[i].add(n)
east = {}
for r in L.itertuples():
    if r.id not in where: continue
    if r.culture == "Roman": where[r.id].add("Roman floors")
    elif r.culture in ("Byzantine", "medieval Italy", "Late Antique", "Coptic"): where[r.id].add("Byzantine, Coptic and medieval Italian")
    elif r.culture == "Ancient Egypt": where[r.id].add("Other shores")
    elif r.culture == "Islamic" and r.region in ("Morocco", "Spain", "Egypt", "Syria", "Turkey"): where[r.id].add(r.region)
    elif r.culture == "Islamic" and r.region in ("Algeria", "Tunisia", "Lebanon", "Palestine, Israel, Jordan", "Portugal", "Balkans", "Greece", "Cyprus", "Libya"): where[r.id].add("Other shores")
    elif r.region in ("Iran", "Central Asia", "India and Pakistan", "Iraq"): east.setdefault(r.id, set()).add(r.region)
n = Counter(len(v) for v in where.values()); print("patterns:", len(where), "ready:", len(ready), "| groups per pattern:", dict(sorted(n.items())))
print("everything recorded there:", {g: c for g, c in Counter(g for v in where.values() for g in v).most_common()})
only = Counter(next(iter(v)) for v in where.values() if len(v) == 1); print("only there:", dict(only.most_common()), "| in two or more:", sum(1 for v in where.values() if len(v) > 1), "| none:", [k for k, v in where.items() if not v][:5])
print("none of these but further east too:", sum(1 for i in where if i in east))
json.dump({i: dict(g=sorted(where[i]), ready=i in ready) for i in where}, open(f"{D}/groups.json", "w"))
