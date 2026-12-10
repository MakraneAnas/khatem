"""Training maps for fake photos: python -m khatem.maps builds the 1,335 Mediterranean patterns into data/maps.

The layout is the one research/scripts/make_maps2.py wrote, so the fake-photo maker reads it unchanged.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from khatem import catalogue, paths, tiles, views


def build(ids: list[str], out: Path) -> dict:
    """Write idx.npy, dist.npy, room.npy and meta.json for these ids into `out`, and return the meta.

    The arrays have one row per requested id; the first len(meta["ids"]) rows are filled.
    meta["skip"] lists [id, reason] for a missing drawing, a drawing that fails to read,
    and one that is empty or too small (room under 60).
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    R, n = views.RES, len(ids)
    A = {k: np.lib.format.open_memmap(out / f"{k}.npy", "w+", dt, (n, q, q))
         for k, dt, q in (("idx", np.uint16, R), ("dist", np.uint8, R), ("room", np.uint16, R // 4))}
    kept, tile, group, skip = [], [], [], []
    for p in ids:
        try:
            pdf = catalogue.drawing(p)
        except FileNotFoundError:
            skip.append([p, "no drawing"])
            continue
        try:
            m = views.build_maps(tiles.read_pdf(pdf)[0])
        except Exception as e:
            skip.append([p, repr(e)[:70]])
            continue
        if m is None or m["room"].max() < 60:
            skip.append([p, "too small or not filled"])
            continue
        k = len(kept)
        for q in A:
            A[q][k] = m[q]
        kept.append(p)
        tile.append(float(m["tile"]))
        group.append(m["group"].tolist())
    for q in A:
        A[q].flush()
    del A  # close the files before anyone opens them again
    meta = dict(ids=kept, tile=tile, group=group, skip=skip)
    (out / "meta.json").write_text(json.dumps(meta))
    return meta


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t0, ids = time.time(), catalogue.mediterranean_ids()
    meta = build(ids, paths.MAPS)
    print(f"{len(meta['ids'])} drawings ready of {len(ids)} in {time.time() - t0:.0f} s; left out {len(meta['skip'])}")
    for s in meta["skip"][:40]:
        print("  ", *s)


if __name__ == "__main__":
    main()
