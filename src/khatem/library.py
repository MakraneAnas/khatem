"""Drawing renders, the browsing index of the library, and the library files of the site.

    python -m khatem.library        thumbnails and the browsing index, in data/library
    python -m khatem.library site   the site's data, in site/public/library
    python -m khatem.library pack   only its pack: every pattern in one file, for a phone to keep

Drawings and records: Tiling Database, Brian Wichmann, MIT Libraries and
Aga Khan Documentation Center, CC BY-NC-SA 2.0.
"""
import argparse
import csv
import gzip
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from khatem import catalogue, cells, paths, records, tiles

CREDIT = "Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0"
PAGE = "https://tilingsearch.mit.edu/HTML/{}.html"


def render(polys, size: int) -> np.ndarray:
    """Each polygon filled with its own colour on white, fitted into the square, y axis up."""
    img = np.full((size, size, 3), 255, np.uint8)
    if not polys:
        return img
    pts = [np.asarray(p, np.float64) for _, p in polys]
    every = np.concatenate(pts)
    lo, hi = every.min(0), every.max(0)
    span = float((hi - lo).max())
    s = (size - 1) / span if span > 0 else 1.0
    off = (size - 1 - (hi - lo) * s) / 2
    shapes = []
    for (colour, _), p in zip(polys, pts):
        q = np.empty_like(p)
        q[:, 0] = (p[:, 0] - lo[0]) * s + off[0]
        q[:, 1] = (hi[1] - p[:, 1]) * s + off[1]
        rgb = tuple(int(round(v * 255)) for v in colour)
        shapes.append(np.round(q * 16).astype(np.int32))
        cv2.fillPoly(img, [shapes[-1]], rgb, lineType=cv2.LINE_8, shift=4)
    fills = {tuple(c) for c, _ in polys}
    if len(fills) == 1:  # line drawings (white pieces drawn by their outlines) would otherwise render as one flat colour
        edge = (0, 0, 0) if sum(next(iter(fills))) / 3 > .5 else (255, 255, 255)
        cv2.polylines(img, shapes, True, edge, thickness=max(1, size // 256), lineType=cv2.LINE_8, shift=4)
    return img


def thumb_name(pattern_id: str) -> str:
    return pattern_id.replace("/", "__") + ".png"


def _records():
    with open(paths.RESEARCH / "data/patterns.csv", encoding="utf-8", newline="") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    groups = json.loads((paths.RESEARCH / "data/groups.json").read_text(encoding="utf-8"))
    return rows, groups


def build_index(ids: list[str], out: Path, thumb: int = 256) -> list[dict]:
    out = Path(out)
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    rows, groups = _records()
    index = []
    for pid in ids:
        r = rows[pid]
        name = thumb_name(pid)
        Image.fromarray(render(tiles.read_pdf(catalogue.drawing(pid))[0], thumb)).save(out / "thumbs" / name)
        index.append({"id": pid, "title": r["title"], "symmetry": r["group"],
                      "stars": sorted({int(n) for n, _ in json.loads(r["stars"] or "[]")}),
                      "regions": groups[pid]["g"], "thumb": f"thumbs/{name}"})
    tmp = out / "index.json.tmp"
    tmp.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, out / "index.json")
    return index


def hexcolour(c) -> str:
    return "#" + "".join(f"{int(round(min(max(float(v), 0), 1) * 255)):02x}" for v in c)


def _file(pid: str, polys: list, lat: dict) -> dict:
    """The pattern file, y pointing down as in SVG. For "repeats" the tiles are the cell's, its corner at the origin
    and |a| = 1; otherwise the whole drawing, its longest side 1 and its top left at the origin."""
    rows, groups = _records()
    r = rows[pid]
    if lat["kind"] == "repeats":
        a, b = np.asarray(lat["a"], float), np.asarray(lat["b"], float)
        o, size = cells.corner(polys, a, b), float(np.hypot(*a))
        shapes = [(c, p) for _, c, p in cells.cell(polys, a, b)]
        move = lambda p: np.column_stack([(p[:, 0] - o[0]) / size, (o[1] - p[:, 1]) / size])
        cell = [[round(float(a[0]) / size, 6), round(-float(a[1]) / size, 6)], [round(float(b[0]) / size, 6), round(-float(b[1]) / size, 6)]]
    else:
        x0, y0, x1, y1 = cells.box_of(polys); size = max(x1 - x0, y1 - y0)
        shapes, cell = polys, []
        move = lambda p: np.column_stack([(p[:, 0] - x0) / size, (y1 - p[:, 1]) / size])
    colours, out = {}, []
    for c, p in shapes:
        q = tiles.clean([tuple(v) for v in move(np.asarray(p, float))], 1.0)
        if q is None:
            continue
        g = colours.setdefault(hexcolour(c), len(colours))
        out.append({"g": g, "pts": [[round(float(x), 4), round(float(y), 4)] for x, y in q]})
    return {"id": pid, "title": r["title"], "page": PAGE.format(pid), "symmetry": r["group"],
            "stars": sorted({int(n) for n, _ in json.loads(r["stars"] or "[]")}), "regions": groups[pid]["g"],
            "kind": lat["kind"], "cell": cell, "groups": list(colours), "tiles": out, "records": records.records(pid),
            "credit": CREDIT}


def pattern(pid: str, lattice: dict | None = None) -> dict:
    """The spec's pattern file for one pattern: its repeat cell (or whole drawing), colour groups, tiles and records.
    `lattice` is cells.find's answer for the drawing, when it is known already."""
    polys = tiles.read_pdf(catalogue.drawing(pid))[0]
    return _file(pid, polys, lattice if lattice is not None else cells.find(polys))


def atlas() -> dict:
    """research/atlas/data.js, read as the data it holds."""
    text = (paths.RESEARCH / "atlas/data.js").read_text(encoding="utf-8")
    return json.loads(re.sub(r"^\s*const DATA\s*=\s*", "", text).rstrip().rstrip(";"))


def pack(out: Path) -> int:
    """Put the pattern files of `out`/p in patterns.bin, each gzipped by itself, one after the other, so that a phone
    keeps one file and opens one pattern of it at a time. patterns.json says where: {"data5__J09A": [start, length]}.
    Returns how many there are."""
    out, where, at = Path(out), {}, 0
    with open(out / "patterns.bin", "wb") as f:
        for p in sorted((out / "p").glob("*.json")):
            b = gzip.compress(p.read_bytes(), 9, mtime=0)  # no date: the same patterns give the same file
            where[p.stem] = [at, f.write(b)]
            at += len(b)
    (out / "patterns.json").write_text(json.dumps(where, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(where)


def build_site(ids: list[str], out: Path, lattices: dict | None = None) -> dict:
    """Write the site's data into `out`: index.json, p/<id>.json, thumbs/<id>.webp (192 px), map.json and the pack.
    `lattices` maps ids to cells.find's answers (data/library/cells.json); missing ones are measured.
    Returns the counts: patterns, each kind, records, and records on the map."""
    out = Path(out)
    (out / "p").mkdir(parents=True, exist_ok=True); (out / "thumbs").mkdir(parents=True, exist_ok=True)
    index, counts = [], Counter()
    for pid in ids:
        polys = tiles.read_pdf(catalogue.drawing(pid))[0]
        lat = (lattices or {}).get(pid) or cells.find(polys)
        p, name = _file(pid, polys, lat), pid.replace("/", "__")
        (out / "p" / f"{name}.json").write_text(json.dumps(p, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        Image.fromarray(render(polys, 192)).save(out / "thumbs" / f"{name}.webp", quality=88)
        dated = [x["years"][0] for x in p["records"] if x["years"]]
        index.append({k: p[k] for k in ("id", "title", "symmetry", "stars", "regions", "kind")}
                     | {"records": len(p["records"]), "first": min(dated) if dated else None, "thumb": f"thumbs/{name}.webp"})
        counts.update({"patterns": 1, p["kind"]: 1, "records": len(p["records"]), "on_map": sum(x["at"] is not None for x in p["records"])})
    (out / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "map.json").write_text(json.dumps({"land": atlas()["land"]}, separators=(",", ":")), encoding="utf-8")
    pack(out)
    return dict(counts)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m khatem.library")
    p.add_argument("command", nargs="?", choices=["index", "site", "pack"], default="index",
                   help="index: thumbnails and the browsing index in data/library; site: the site's data in site/public/library; "
                        "pack: only the one file of every pattern in it")
    a = p.parse_args(argv)
    t = time.time()
    if a.command == "index":
        index = build_index(catalogue.mediterranean_ids(), paths.LIBRARY)
        print(f"{len(index)} patterns indexed in {time.time() - t:.0f} s")
        return
    out = paths.ROOT / "site/public/library"
    if a.command == "pack":
        n = pack(out)
        print(f"{n:,} patterns in {out / 'patterns.bin'}, {(out / 'patterns.bin').stat().st_size / 1e6:.1f} MB ({time.time() - t:.0f} s)")
        return
    known = paths.LIBRARY / "cells.json"
    lattices = json.loads(known.read_text(encoding="utf-8")) if known.exists() else None
    c = build_site(catalogue.mediterranean_ids(), out, lattices)
    print(f"{c['patterns']} patterns: {c.get('repeats', 0)} repeat, {c.get('border', 0)} borders, {c.get('drawn', 0)} as drawn; "
          f"{c['records']} records, {c['on_map']} on the map ({time.time() - t:.0f} s"
          + (", repeat cells from data/library/cells.json)" if lattices else ")"))


if __name__ == "__main__":
    main()
