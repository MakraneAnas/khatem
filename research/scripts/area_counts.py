import re, sys, itertools, collections
sys.stdout.reconfigure(encoding="utf-8")
root = sys.argv[1]
names = dict(SPA="Spain", MOR="Morocco", EGY="Egypt", SYR="Syria", TUR="Turkey", IRA="Iran", TRA="Central Asia", IND="India")
A = {}
for c in names:
    s = open(f"{root}/area/{c}L.htm", encoding="utf-8", errors="replace").read()
    A[c] = set(re.findall(r"HTML/(data\d+/[A-Za-z0-9_\-]+)\.html", s))
u = set().union(*A.values())
print("patterns with at least one of the eight areas:", len(u))
med = ["SPA", "MOR", "EGY", "SYR", "TUR"]
m = set().union(*(A[c] for c in med))
print("in at least one Mediterranean area (Spain, Morocco, Egypt, Syria, Turkey):", len(m))
east = set().union(*(A[c] for c in ("IRA", "TRA", "IND")))
print("Mediterranean only:", len(m - east), " Mediterranean and further east:", len(m & east))
for c in names:
    print(f"{names[c]:13s} total {len(A[c]):4d}  only here {sum(1 for p in A[c] if sum(p in A[k] for k in A) == 1):4d}")
n = collections.Counter(sum(p in A[k] for k in A) for p in u)
print("number of areas -> patterns:", dict(sorted(n.items())))
nm = collections.Counter(sum(p in A[k] for k in med) for p in m)
print("number of Mediterranean areas -> patterns:", dict(sorted(nm.items())))
print("\nshared patterns, and share of the smaller list (overlap)")
for a, b in itertools.combinations(names, 2):
    k = len(A[a] & A[b])
    print(f"{names[a]:13s}{names[b]:13s}{k:4d}  overlap {k/min(len(A[a]),len(A[b])):.2f}  jaccard {k/len(A[a]|A[b]):.3f}")
print("\nin all five Mediterranean areas:", sorted(p for p in m if all(p in A[c] for c in med)))
