"""Read the tiles of a Tiling Database drawing, and compare sets of tile shapes.

read_pdf(path)      -> list of (colour, [(x, y), ...])
classes(polygons)   -> list of dict(n, ang, edge, area, count): the distinct tile shapes of a pattern
same_set(a, b)      -> do two patterns use exactly the same tile shapes?
"""
import math, re

import pypdf


def read_pdf(path):
    """Filled polygons of the first page. The drawings only use m, l, h, re, c, f, S and colours."""
    pg = pypdf.PdfReader(path).pages[0]
    data = pg.get_contents().get_data().decode("latin-1")
    out, st, path_, cur, col = [], [], [], [], (0, 0, 0)
    ctm, stack = (1, 0, 0, 1, 0, 0), []

    def pt(x, y):
        a, b, c, d, e, f = ctm
        return a * x + c * y + e, b * x + d * y + f

    curved = False
    for tok in re.findall(r"/[^\s/\[\]()<>]+|[-+]?\d*\.?\d+|[A-Za-z*']+|\[|\]|\([^)]*\)|<[^>]*>", data):
        if re.fullmatch(r"[-+]?\d*\.?\d+", tok):
            st.append(float(tok)); continue
        if tok == "q": stack.append((ctm, col))
        elif tok == "Q":
            if stack: ctm, col = stack.pop()
        elif tok == "cm" and len(st) >= 6:
            a, b, c, d, e, f = st[-6:]; A, B, C, D, E, F = ctm
            ctm = (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F)
        elif tok == "rg" and len(st) >= 3: col = tuple(st[-3:])
        elif tok == "g" and st: col = (st[-1],) * 3
        elif tok == "k" and len(st) >= 4:
            c, m, y, k = st[-4:]; col = tuple((1 - v) * (1 - k) for v in (c, m, y))
        elif tok == "m" and len(st) >= 2:
            if cur: path_.append(cur)
            cur = [pt(*st[-2:])]
        elif tok == "l" and len(st) >= 2: cur.append(pt(*st[-2:]))
        elif tok in ("c", "v", "y") and len(st) >= 2:
            cur.append(pt(*st[-2:])); curved = True
        elif tok == "re" and len(st) >= 4:
            x, y, w, h = st[-4:]
            if cur: path_.append(cur)
            path_.append([pt(x, y), pt(x + w, y), pt(x + w, y + h), pt(x, y + h)]); cur = []
        elif tok in ("f", "F", "f*", "b", "b*", "B", "B*"):
            if cur: path_.append(cur)
            out += [(col, p) for p in path_ if len(p) >= 3]
            path_, cur = [], []
        elif tok in ("S", "s", "n", "W", "W*"):
            if tok not in ("W", "W*"): path_, cur = [], []
        elif tok == "h": pass
        else:
            pass
        st = []
    return out, curved


def area(p):
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2


def clean(p, scale):
    """drop repeated points and points in the middle of a straight side; make it counter-clockwise"""
    q = []
    for a in p:
        if not q or math.hypot(a[0] - q[-1][0], a[1] - q[-1][1]) > 1e-3 * scale: q.append(a)
    if len(q) > 1 and math.hypot(q[0][0] - q[-1][0], q[0][1] - q[-1][1]) <= 1e-3 * scale: q.pop()
    if len(q) < 3: return None
    if area(q) < 0: q = q[::-1]
    done = False
    while not done and len(q) > 3:
        done = True
        for i in range(len(q)):
            a, b, c = q[i - 1], q[i], q[(i + 1) % len(q)]
            t = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]) - math.atan2(c[1] - b[1], c[0] - b[0]))
            t = (t + 180) % 360 - 180
            if abs(t) < 1.2:
                q.pop(i); done = False; break
            if abs(t) > 178.8:  # a line that goes out and comes straight back
                q.pop(i); done = False
                j = i % len(q)
                if math.hypot(q[j][0] - q[j - 1][0], q[j][1] - q[j - 1][1]) <= 1e-3 * scale: q.pop(j)
                break
    return q if len(q) >= 3 and area(q) > 0 else None


def shape(q):
    n = len(q); ang, edge = [], []
    for i in range(n):
        a, b, c = q[i - 1], q[i], q[(i + 1) % n]
        t = math.degrees(math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0]))
        t = (t + 180) % 360 - 180
        ang.append(180 - t); edge.append(math.hypot(c[0] - b[0], c[1] - b[1]))  # edge i leaves vertex i
    return ang, edge


def fits(a, b, tol_ang=1.5, tol_len=.06, lengths=True):
    """same tile up to turning, flipping and scaling?"""
    if a["n"] != b["n"]: return False
    n = a["n"]; A, E = a["ang"], a["edge"]; pa = sum(E)
    for flip in (False, True):
        B, F = b["ang"], b["edge"]; pb = sum(F)
        if flip: B, F = B[::-1], F[::-1][1:] + F[::-1][:1]
        for k in range(n):
            if all(abs(A[i] - B[(i + k) % n]) <= tol_ang for i in range(n)) and (not lengths or all(abs(E[i] / pa - F[(i + k) % n] / pb) <= tol_len / n * 2 for i in range(n))):
                return True
    return False


def classes(polys, min_share=0.0):
    if not polys: return []
    big = max(abs(area(p)) for p in polys) ** .5
    out = []
    for p in polys:
        q = clean(p, big)
        if q is None or abs(area(q)) < 1e-5 * big * big: continue
        ang, edge = shape(q); c = dict(n=len(q), ang=ang, edge=edge, area=abs(area(q)), count=1)
        for o in out:
            if abs(o["area"] - c["area"]) < .03 * o["area"] and fits(o, c): o["count"] += 1; break
        else: out.append(c)
    tot = sum(o["count"] for o in out)
    return sorted([o for o in out if o["count"] >= min_share * tot], key=lambda o: -o["area"])


def same_set(a, b, lengths=True, sizes=True):
    """every tile of a is a tile of b and the other way round (and, if asked, in the same relative sizes)"""
    if not a or not b or len(a) != len(b): return False
    used, pairs = set(), []
    for x in a:
        for j, y in enumerate(b):
            if j not in used and fits(x, y, lengths=lengths): used.add(j); pairs.append((x["area"], y["area"])); break
        else: return False
    if sizes:
        r = [p / q for p, q in pairs]
        return max(r) / min(r) < 1.12
    return True
