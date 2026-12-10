"""Collect the vector drawings of the Tiling Database, slowly and resumably.

usage: python -I crawl_drawings.py <tiling folder> <seconds between requests>

The site is CC BY-NC-SA 2.0. One connection, one page at a time.
"""
import glob, http.client, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8")
root, pause = sys.argv[1], float(sys.argv[2])
out = os.path.join(root, "pdf")
os.makedirs(out, exist_ok=True)
LINK = re.compile(r"HTML/(data\d+)/([A-Za-z0-9_\-]+)\.html", re.I)


def links(path):
    s = open(path, encoding="utf-8", errors="replace").read()
    return [(a, b) for a, b in LINK.findall(s)]


first = []
for c in ("MOR", "SPA", "EGY", "SYR", "TUR"):
    first += links(f"{root}/area/{c}L.htm")
first += links(f"{root}/FirstUsage.html")
rest = []
for f in sorted(glob.glob(f"{root}/area/*.htm")) + sorted(glob.glob(f"{root}/*.htm*")) + sorted(glob.glob(f"{root}/search/*.html")):
    rest += links(f)
roman = [x for x in rest if x[1].upper().startswith("ROMAN")]

order, seen = [], set()
for x in first + roman + rest:
    if x not in seen:
        seen.add(x)
        order.append(x)
todo = [x for x in order if not os.path.exists(f"{out}/{x[0]}__{x[1]}.pdf")]
print(len(order), "pages known,", len(todo), "to fetch", flush=True)

con, bad, t0 = None, [], time.time()
for i, (d, n) in enumerate(todo):
    for attempt in range(3):
        try:
            if con is None:
                con = http.client.HTTPSConnection("tilingsearch.mit.edu", timeout=40)
            con.request("GET", f"/contents/{d}/{n}.pdf", headers={"User-Agent": "Mozilla/5.0 (research client)"})
            r = con.getresponse()
            body = r.read()
            if r.status == 200:
                with open(f"{out}/{d}__{n}.pdf", "wb") as f:
                    f.write(body)
            else:
                bad.append((d, n, r.status))
                if r.status in (403, 429, 503):
                    print("server said", r.status, "- stopping", flush=True)
                    sys.exit(2)
            break
        except (http.client.HTTPException, OSError) as e:
            con = None
            time.sleep(3 * (attempt + 1))
    else:
        bad.append((d, n, "error"))
    if (i + 1) % 250 == 0:
        print(i + 1, "done,", round(time.time() - t0), "s,", len(bad), "bad", flush=True)
    time.sleep(pause)
print("finished", len(todo), "in", round(time.time() - t0), "s; bad:", bad[:20], flush=True)
