"""Drawing renders and the browsing index of the library.

Drawings and records: Tiling Database, Brian Wichmann, MIT Libraries and
Aga Khan Documentation Center, CC BY-NC-SA 2.0.
"""
import csv
import json
import os
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from khatem import catalogue, paths, tiles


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


def main():
    t = time.time()
    index = build_index(catalogue.mediterranean_ids(), paths.LIBRARY)
    print(f"{len(index)} patterns indexed in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
