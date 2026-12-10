"""real-photo scores split by material; the labels were given by eye from numbered sheets without results"""
import json, sys
import numpy as np
S = sys.argv[1]
FLAT = "3 7 9 10 12 18 19 20 26 29 32 37 38 39 41 45 47 48 50 52 53 56 57 58 60 61 65 66 68 69 71 73 76 77 79 81 82 86 97 98 99 106 108 109 112 116 121 123 125 129 138 140 141 142 144 145 146 147 148 149 150 156 157 158 160 162 165 168 172 176 180 181 185 190 191 193 194 195 197 201 206"
names = json.load(open(f"{S}/out/look/order.json")); R = json.load(open(f"{S}/out/real_test.json")); flat = {names[int(i)] for i in FLAT.split()}
json.dump({n: "flat" if n in flat else "relief" for n in names}, open(f"{S}/out/material.json", "w"), indent=0)
P = R["photos"]; T = [n for n in P if P[n]["part"] == "test"]; rng = np.random.default_rng(0); out = {}
def line(lab, ns):
    v = np.array([P[n]["rank"] for n in ns]); d = {"n": len(v)}
    for k in (1, 5, 10, 20):
        b = [np.mean(rng.choice(v, len(v)) <= k) for _ in range(2000)]; d[k] = [round(float(np.mean(v <= k)), 3), round(float(np.percentile(b, 2.5)), 2), round(float(np.percentile(b, 97.5)), 2)]
    out[lab] = d; print(f"{lab:34s} n={len(v):3d}  " + "  ".join(f"top{k} {d[k][0]:.2f} ({d[k][1]:.2f}-{d[k][2]:.2f})" for k in (1, 5, 10, 20)))
line("all test photos", T); line("flat tile or stone inlay", [n for n in T if n in flat]); line("carved, pierced or painted relief", [n for n in T if n not in flat])
for c in ("mor", "spa", "egy", "syr", "tur"):
    for lab, q in (("flat", [n for n in T if n in flat and n[:3] == c]), ("relief", [n for n in T if n not in flat and n[:3] == c])):
        if len(q) >= 4: line(f"  {c} {lab}", q)
json.dump(out, open(f"{S}/out/by_material.json", "w"), indent=1)
m = [(P[n]["rank"], n, P[n]["truth"][0], P[n]["guess"][0]) for n in T if n in flat and P[n]["rank"] > 5]; print(len(m), "flat test photos outside the first five:"); print("\n".join(f"  rank {a:4d} {b} truth {c} guess {d}" for a, b, c, d in sorted(m)))
g = {}
for n in T: g[P[n]["guess"][0]] = g.get(P[n]["guess"][0], 0) + (P[n]["rank"] != 1)
print("wrong first guesses that come back most:", sorted(((v, k) for k, v in g.items()), reverse=True)[:8])
