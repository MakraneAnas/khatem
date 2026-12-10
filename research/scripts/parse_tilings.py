"""Turn the saved pattern pages into two tables.

usage: python -I parse_tilings.py <tiling folder> <output folder>

patterns.csv   one row per pattern: symmetry, angle unit, stars, polygons
sightings.csv  one row per reference: place text, source, dates
"""
import csv, glob, html, json, os, re, sys

sys.stdout.reconfigure(encoding="utf-8")
root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
NUM = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
POLY = {"equilateral triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6, "heptagon": 7, "octagon": 8,
        "enneagon": 9, "decagon": 10}


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def fix(s):
    """undo UTF-8 text that was stored twice, such as 'CastÃ©ra'"""
    if re.search("[ÃÄÅ]", s):
        try:
            return s.encode("cp1252").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            try:
                return s.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                return s
    return s


def num(w):
    w = w.strip().lower()
    return int(w) if w.isdigit() else NUM.get(w)


def years(s):
    """'(876-9AD, 261-4AH)', '(1305AD, ...)', '(14th century AD)', '(12-13th century AD)' -> (from, to)"""
    s = s.strip("() ")
    m = re.match(r"(\d{1,2})(?:st|nd|rd|th)?\s*(?:-|to)\s*(\d{1,2})(?:st|nd|rd|th)\s+centur", s)
    if m:
        a, b = int(m[1]), int(m[2])
        return (a - 1) * 100 + 1, b * 100
    m = re.match(r"(\d{1,2})(?:st|nd|rd|th)\s+centur", s)
    if m:
        c = int(m[1])
        return (c - 1) * 100 + 1, c * 100
    m = re.match(r"(\d{1,4})\s*(?:-\s*(\d{1,4}))?\s*AD", s)
    if m:
        a = int(m[1])
        if not m[2]:
            return a, a
        b = m[2]
        b = int(m[1][: len(m[1]) - len(b)] + b) if len(b) < len(m[1]) else int(b)
        return a, b
    return None


pats, sights, oddities = [], [], []
for f in sorted(glob.glob(f"{root}/pages/data*__*.html")):
    s = open(f, encoding="utf-8", errors="replace").read()
    pid = os.path.basename(f)[:-5].replace("__", "/")
    m = re.search(r'(?is)<h1[^>]*>(.*?)</h1>', s)
    title = text(m[1]) if m else ""
    geo = re.search(r"(?is)<h2>Geometry</h2>.*?<ul>(.*?)</ul>", s)
    items = [text(x) for x in re.split(r"(?i)<li>", geo[1])[1:]] if geo else []
    row = dict(id=pid, title=title, group="", angle="", stars="", polygons="", n_drawn="", two_colour="", interlace="", kind="")
    stars, polys = [], []
    for it in items:
        if m := re.search(r"group of the tiling is (.+?)\s*\(\s*([a-z0-9.]+)\s*\)", it):
            row["group"] = m[2]
        elif "not symmetric" in it or "no symmetry" in it.lower():
            row["group"] = "none"
        if m := re.search(r"multiple of ([\d.]+)\s*°", it):
            row["angle"] = m[1]
        for m in re.finditer(r"(\w+)\s+(?:\"?regular\"?\s+)?([\w]+)-pointed star polygons?(?: with vertex angles? of ([\d.]+)\s*°)?", it):
            k = num(m[2])
            if k is None:
                oddities.append((pid, it))
            stars.append([k, float(m[3]) if m[3] else None])
        if it.startswith("Contains") and "star" not in it:
            for name, k in POLY.items():
                if name in it:
                    polys.append(k)
            polys += [int(x) for x in re.findall(r"(\d+)-gon", it)]
        if m := re.search(r"about (\d+) polygons", it):
            row["n_drawn"] = m[1]
        if "two-colour" in it or "coloured with two" in it or "interlace condition" in it:
            row["two_colour"] = "no" if " not " in it else "yes"
        if "interlace condition" in it and " not " not in it:
            row["interlace"] = "yes"
        if "frieze" in it.lower():
            row["kind"] = "frieze"
    row["stars"] = json.dumps(stars)
    row["polygons"] = json.dumps(sorted(set(polys)))
    ref = re.search(r'(?is)Publications referenced:.*?<ol[^>]*>(.*?)</ol>', s)
    refs = re.split(r"(?i)<li>", ref[1])[1:] if ref else []
    for r in refs:
        lab = re.search(r"(?is)<b>(.*?)</b>", r)
        key = re.search(r"\[([a-z0-9]+)\]", r)
        head, tail = (re.split(r"<i> (?:from|of) </i>", r, maxsplit=1) + [""])[:2]
        place = re.sub(r"(?is)<b>.*?</b>", "", head)
        place = fix(text(place).strip())
        if place.startswith("(") and place.endswith(")"):
            place = place[1:-1]
        d = re.search(r"\((\d[^()]*?(?:AD|century AD|centuries AD)[^()]*)\)\s*$", text(tail) if tail else "")
        y = years(d[1]) if d else None
        sights.append(dict(id=pid, label=text(lab[1]) if lab else "", place=place, source=key[1] if key else "",
                           date=d[1] if d else "", y0=y[0] if y else "", y1=y[1] if y else ""))
        if d and not y:
            oddities.append((pid, "date", d[1]))
    row["n_refs"] = len(refs)
    note = re.search(r'(?is)</center>\s*<div class="p"><!----></div>(.*?)<center><h2>Geometry', s)
    row["note"] = text(note[1]) if note else ""
    row["photos"] = len(re.findall(r"patterninislamicart\.com/archive", s))
    pats.append(row)

with open(f"{out}/patterns.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, pats[0].keys()); w.writeheader(); w.writerows(pats)
with open(f"{out}/sightings.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, sights[0].keys()); w.writeheader(); w.writerows(sights)
print(len(pats), "patterns,", len(sights), "references,", sum(1 for x in sights if x["place"]), "with a place,", sum(1 for x in sights if x["y0"] != ""), "with a date")
print("no group:", sum(1 for p in pats if not p["group"]), " no angle:", sum(1 for p in pats if not p["angle"]), " odd:", len(oddities))
for o in oddities[:25]:
    print("  ", o)
