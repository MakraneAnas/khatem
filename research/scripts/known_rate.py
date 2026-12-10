"""Take one book away: what share of its patterns (in one country) do the other books already have, anywhere in the world?"""
import sys, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]; L = pd.read_csv(f"{D}/located.csv"); s = pd.read_csv(f"{D}/sightings.csv")
allsrc = s[s.source.notna()].groupby("id").source.apply(set)
I = L[(L.culture == "Islamic") & L.source.notna()]
print("country, patterns, share of a book's patterns that another book also has (books with 10+ patterns there, weighted), per book")
for c in ("Morocco", "Spain", "Egypt", "Syria", "Turkey", "Iran", "Central Asia", "India and Pakistan"):
    x = I[I.region == c]; B = x.groupby("source").id.apply(lambda q: sorted(set(q))); B = B[(B.map(len) >= 10) & (B.index != "pc")]
    r = {b: np.mean([len(allsrc[i] - {b}) > 0 for i in v]) for b, v in B.items()}; w = sum(len(B[b]) * r[b] for b in B.index) / sum(map(len, B))
    print(f"{c:20s}{x.id.nunique():4d}  {w:.2f}   " + ", ".join(f"{b} {len(B[b])}:{r[b]:.2f}" for b in B.index[np.argsort([-len(v) for v in B])][:9]))
