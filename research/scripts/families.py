"""Does each region have its own geometry? Can the geometry alone say where a pattern was recorded? How many are missing?

usage: python -I families.py <out folder>        reads patterns.csv and located.csv
"""
import json, re, sys, warnings
from collections import Counter

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8")
D = sys.argv[1]
p = pd.read_csv(f"{D}/patterns.csv").set_index("id")
L = pd.read_csv(f"{D}/located.csv")
p["S"] = p.stars.map(json.loads)
p["P"] = p.polygons.map(json.loads)

GROUPS = {
    "Roman floors": L.culture == "Roman",
    "Morocco": (L.culture == "Islamic") & (L.region == "Morocco"),
    "Spain": (L.culture == "Islamic") & (L.region == "Spain"),
    "Egypt": (L.culture == "Islamic") & (L.region == "Egypt"),
    "Syria": (L.culture == "Islamic") & (L.region == "Syria"),
    "Turkey": (L.culture == "Islamic") & (L.region == "Turkey"),
    "Iran": (L.culture == "Islamic") & (L.region == "Iran"),
    "Central Asia": (L.culture == "Islamic") & (L.region == "Central Asia"),
    "India": (L.culture == "Islamic") & (L.region == "India and Pakistan"),
}
ids = {k: sorted(set(L[m].id)) for k, m in GROUPS.items()}


def has(i, n):
    return any(a == n for a, _ in p.S[i])


# ---------------------------------------------------------------- 1. star families by region
print("share of patterns that contain a star with that many points, in %")
pts = [5, 6, 7, 8, 9, 10, 12, 14, 16, 18, 20, 24]
rows = {}
for k, v in ids.items():
    d = {f"{n}": round(100 * np.mean([has(i, n) for i in v]), 0) for n in pts}
    d["khatem"] = round(100 * np.mean([any(a == 8 and b == 90 for a, b in p.S[i]) for i in v]), 0)
    d["none"] = round(100 * np.mean([not any(a and a >= 5 for a, _ in p.S[i]) for i in v]), 0)
    d["no star"] = round(100 * np.mean([len(p.S[i]) == 0 for i in v]), 0)
    d["square sym."] = round(100 * np.mean([str(p.group[i]).startswith("p4") for i in v]), 0)
    d["hexagon sym."] = round(100 * np.mean([str(p.group[i])[:2] in ("p6", "p3") for i in v]), 0)
    d["n"] = len(v)
    rows[k] = d
T = pd.DataFrame(rows).T.astype(int)
print(T.to_string())
T.to_csv(f"{D}/families.csv", encoding="utf-8")

# ---------------------------------------------------------------- 2. from geometry to region
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import confusion_matrix


def feats(i):
    S, P = p.S[i], p.P[i]
    f = {}
    for n in pts:
        f[f"star{n}"] = float(has(i, n))
    for n, a in Counter((n, a) for n, a in S if a).items():
        f[f"s{n[0]}@{round(n[1])}"] = float(a)
    for q in P:
        f[f"poly{q}"] = 1.0
    f["nstars"] = len(S)
    f["maxstar"] = max([a for a, _ in S if a] or [0])
    f["group_" + str(p.group[i])] = 1.0
    f["angle"] = p.angle[i] if pd.notna(p.angle[i]) else -1
    f["twocol"] = float(p.two_colour[i] == "yes")
    return f


def building(i):
    """first place named for this pattern: patterns of one building stay on the same side of the split"""
    x = L[L.id == i].place
    return re.split(r"[,.]", x.iloc[0])[0].strip().lower()


def test(name, classes):
    """classes: label -> list of region names; a pattern counts only when all its sightings are in one label"""
    lab = {}
    for c, rs in classes.items():
        for r in rs:
            for i in ids[r]:
                lab.setdefault(i, set()).add(c)
    use = [i for i, s in lab.items() if len(s) == 1]
    y = np.array([next(iter(lab[i])) for i in use])
    F = pd.DataFrame([feats(i) for i in use]).fillna(0.0)
    keep = F.columns[(F != 0).sum() >= 5]
    X = F[keep].to_numpy()
    g = np.array([building(i) for i in use])
    cs = list(classes)
    pr = np.empty(len(y), object)
    P = np.zeros((len(y), len(cs)))
    for rep in range(1):
        for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=rep).split(X, y, g):
            m = RandomForestClassifier(500, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=2, random_state=rep).fit(X[tr], y[tr])
            pr[te] = m.predict(X[te])
            P[te] = m.predict_proba(X[te])[:, [list(m.classes_).index(c) for c in cs]]
    acc = np.mean(pr == y)
    bal = np.mean([np.mean(pr[y == c] == c) for c in cs])
    print(f"\n{name}: {len(y)} patterns, {len(keep)} geometry features, {len(set(g))} buildings, 5 folds split by building")
    print(f"  right: {acc:.2f}   always the biggest class: {max(Counter(y).values())/len(y):.2f}   mean per class: {bal:.2f} (pure chance {1/len(cs):.2f})")
    C = pd.DataFrame(confusion_matrix(y, pr, labels=cs), index=cs, columns=["-> " + c for c in cs])
    print(C.to_string())
    m = RandomForestClassifier(500, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=2, random_state=0).fit(X, y)
    top = sorted(zip(m.feature_importances_, keep), reverse=True)[:12]
    print("  what it looks at:", ", ".join(f"{k} {v:.2f}" for v, k in top))
    return acc, bal


test("Roman floor, Morocco and Spain, or Egypt, Syria and Turkey",
     {"Roman": ["Roman floors"], "west": ["Morocco", "Spain"], "east Med": ["Egypt", "Syria", "Turkey"]})
test("west or east of the Islamic Mediterranean", {"west": ["Morocco", "Spain"], "east Med": ["Egypt", "Syria", "Turkey"]})
test("Morocco or Spain", {"Morocco": ["Morocco"], "Spain": ["Spain"]})
test("five countries", {c: [c] for c in ("Morocco", "Spain", "Egypt", "Syria", "Turkey")})

# ---------------------------------------------------------------- 3. how many are still missing
print("\nhow many patterns are not in the catalogue yet (Chao2: buildings are the samples, patterns are the species)")
Z = L.copy()
Z["b"] = Z.place.str.split(r"\.\s", regex=True).str[0].str.strip().str.lower()


def chao(x, name):
    n = x.drop_duplicates(["id", "b"]).groupby("id").size()
    q1, q2, S, t = int((n == 1).sum()), int((n == 2).sum()), len(n), x.b.nunique()
    k = (t - 1) / t
    est = S + k * q1 * (q1 - 1) / (2 * (q2 + 1))
    r = q1 / q2
    var = q2 * (k * r**2 / 2 + k**2 * r**3 + k**2 * r**4 / 4)
    T0 = est - S
    c = np.exp(1.96 * np.sqrt(np.log(1 + var / T0**2)))
    cov = 1 - q1 / n.sum()
    print(f"  {name:34s} seen {S:5d} in {t:4d} places; once {q1}, twice {q2}; estimate at least {est:6.0f} (95% {S+T0/c:.0f} to {S+T0*c:.0f}); chance the next sighting is already known {cov:.2f}")


isl = Z[Z.culture == "Islamic"]
chao(isl, "Islamic, all regions")
chao(isl[isl.region.isin(["Morocco", "Spain", "Egypt", "Syria", "Turkey", "Algeria", "Tunisia", "Lebanon", "Palestine, Israel, Jordan", "Portugal"])], "Islamic, Mediterranean")
for c in ("Morocco", "Spain", "Egypt", "Turkey", "Iran"):
    chao(isl[isl.region == c], c)
chao(Z[Z.culture == "Roman"], "Roman floors")
