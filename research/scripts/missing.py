"""How many patterns are not in the catalogue yet? Two ways: buildings as samples, books as samples. Plus pairs of books (mark and recapture)."""
import sys, itertools, numpy as np, pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]
L = pd.read_csv(f"{D}/located.csv"); s = pd.read_csv(f"{D}/sightings.csv")
isl_ids = set(L[L.culture == "Islamic"].id)
L["b"] = L.place.str.split(r"\.\s", regex=True).str[0].str.strip().str.lower()
REG = {"Islamic, all": None, "Islamic Mediterranean": ["Morocco", "Spain", "Egypt", "Syria", "Turkey", "Algeria", "Tunisia", "Lebanon", "Palestine, Israel, Jordan", "Portugal"], "Morocco": ["Morocco"], "Spain": ["Spain"], "Egypt": ["Egypt"], "Turkey": ["Turkey"], "Iran": ["Iran"]}
def chao(n, t):
    q1, q2, S = int((n == 1).sum()), int((n == 2).sum()), len(n); k = (t - 1) / t
    est = S + k * q1 * (q1 - 1) / (2 * (q2 + 1)); r = q1 / max(q2, 1); var = q2 * (k * r**2 / 2 + k**2 * r**3 + k**2 * r**4 / 4); T = est - S; c = np.exp(1.96 * np.sqrt(np.log(1 + var / T**2)))
    return f"seen {S:5d} in {t:4d}; once {q1:4d}, twice {q2:3d}; at least {est:5.0f} ({S+T/c:.0f} to {S+T*c:.0f})"
I = L[L.culture == "Islamic"]
for k, v in REG.items():
    x = I if v is None else I[I.region.isin(v)]
    print(f"{k:22s} buildings: {chao(x.drop_duplicates(['id','b']).groupby('id').size(), x.b.nunique())}")
    y = x[x.source.notna()]
    print(f"{'':22s} books:     {chao(y.drop_duplicates(['id','source']).groupby('id').size(), y.source.nunique())}")
print("\nbiggest books per country, and what two of them have in common (N = a*b/common)")
for c in ("Morocco", "Spain", "Egypt", "Turkey"):
    x = I[I.region == c]; B = x.groupby("source").id.apply(set); B = B[B.map(len) >= 25]; print(c, {k: len(v) for k, v in B.sort_values(key=lambda q: -q.map(len)).items()})
    for a, b in itertools.combinations(B.index, 2):
        m = len(B[a] & B[b])
        if m: print(f"    {a} + {b}: {len(B[a])} and {len(B[b])}, {m} in both -> about {(len(B[a])+1)*(len(B[b])+1)/(m+1)-1:.0f}")
