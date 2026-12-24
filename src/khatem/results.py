"""The numbers and pictures of the page "How well it works", from the reports of the final test.

    python -m khatem.results     writes site/public/results. Unlike the site's other data it is kept in git: it is the
                                 record of the score.

The drawings: Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan Documentation Center, CC BY-NC-SA 2.0.
The photos are openly licensed, and each keeps its author, licence and page.
"""
import json
import re
import sys

import numpy as np
from PIL import Image

from khatem import library, paths, phone, records
from khatem.photos import place
from khatem.photos.load import load_photo

PHONE = "Pixel 9 Pro XL"   # the phone of runs/phone/reports.jsonl
# Real photos shown beside fake ones of the same pattern, all from the validation side, and which three of twenty fakes
# are shown: picked by eye, for their range.
PAIRS = {"28dc1d638889#0": (12, 2, 10), "0a511f2293ee#0": (16, 15, 19), "272751e86383#0": (14, 0, 15), "a3f4d146a100#0": (4, 10, 14)}
# Commons has these buildings under names a reader wouldn't know.
NAMES = {"Alcazar, Seville": "Alcázar, Seville", "Fontaine Houbous Casablanca": "Fountain in the Habous quarter, Casablanca",
         "Glaoui Kasbah": "Glaoui Kasbah, Morocco", "Mekhnes Place El-Hedine": "El-Hedine Square, Meknes",
         "mallah de tetouan": "Mellah, Tetouan"}
CREDIT = """The pictures in this folder.

Real photos: from Wikimedia Commons, cropped, straightened and made smaller. results.json gives each one's author,
licence and page. Each picture keeps its photo's licence.

Fake photos: made by Khatem from drawings of the Tiling Database, Brian Wichmann, MIT Libraries and Aga Khan
Documentation Center, https://tilingsearch.mit.edu/, and shared like them under CC BY-NC-SA 2.0,
https://creativecommons.org/licenses/by-nc-sa/2.0/
"""


def _drawn_again(values, buildings: list[str], n_boot: int = 10_000, seed: int = 0) -> tuple[float | None, float | None]:
    """A 95% interval for the mean of `values` when whole buildings are drawn again. Photos of one building are alike,
    so drawing single photos again would make the interval too narrow. One building alone gives none."""
    names, of = np.unique(buildings, return_inverse=True)
    if len(names) < 2:
        return None, None
    total, count = np.bincount(of, np.asarray(values, float)), np.bincount(of)
    draw = np.random.default_rng(seed).integers(0, len(names), (n_boot, len(names)))
    lo, hi = np.percentile(total[draw].sum(1) / count[draw].sum(1), [2.5, 97.5])
    return round(float(lo), 4), round(float(hi), 4)


def by_building(hits: list[bool], buildings: list[str]) -> tuple[float | None, float | None]:
    """The 95% interval of a share of right answers, `buildings` naming each answer's building."""
    return _drawn_again(hits, buildings)


def compare(a: dict, b: dict, buildings: dict, k: int) -> dict:
    """Two reports on the same photos, those `buildings` names: how much more often a has the right pattern in its
    first k than b, the interval of that, and the photos that only one of them has."""
    x, y = ({r["id"]: r["rank"] <= k for r in report["items"] if r["id"] in buildings} for report in (a, b))
    if x.keys() != y.keys():
        raise ValueError("the two reports don't hold the same photos")
    d = np.array([x[i] - y[i] for i in x])
    lo, hi = _drawn_again(d, [buildings[i] for i in x])
    return {"diff": round(float(d.mean()), 4), "lo": lo, "hi": hi, "only_a": int((d > 0).sum()), "only_b": int((d < 0).sum())}


def credit(p: dict) -> dict:
    """What is shown with a photo. A photo that isn't openly licensed is refused."""
    return {"place": NAMES.get(p["building"], p["building"]), "author": re.split(r" >| from ", p["artist"])[0],   # Flickr adds a slogan and a town
            "licence": p["licence"], "licence_url": phone.licence_url(p["licence"]), "page": p["page"]}


def _report(name: str, model: str, milestone: str) -> dict:
    f = paths.RUNS / "eval" / f"{name}-test.json"
    r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if r.get("milestone") is None or (milestone == "final" and r["milestone"] != milestone):
        raise ValueError(f"there is no {milestone} test in {f}: "
                         f"run python -m khatem.evaluate run --model {model} --side test --milestone {milestone}")
    return r


def _items() -> dict:
    return {p["id"]: p for p in json.loads((paths.PHOTOS / "photoset.json").read_text(encoding="utf-8"))["items"]}


def _texts(pid: str) -> list[str]:
    """What the catalogue says of a pattern's places: its title, then its records."""
    return [library._records()[0][pid]["title"], *(f"{r['place']} {r['note']}" for r in records.records(pid))]


def _speed() -> dict:
    """The last time the phone went through the whole validation side. A laptop that calls itself a phone doesn't count:
    its graphics chip gives it away."""
    rows = [json.loads(x) for x in (paths.RUNS / "phone/reports.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    r = [r for r in rows if "photos" in r and r["gpu"].startswith("arm")][-1]
    return {"phone": PHONE, "photos": r["photos"], "median": round(r["photo"] / 1000, 1), "slowest": round(r["slowest"] / 1000, 1)}


def numbers() -> dict:
    """The page's numbers, tile walls only, from the final test of the app and the earlier one of the baseline."""
    app = _report("phone", "phone", "final")
    baseline, computer = _report("dinov2", "dinov2", "week1"), _report("long-3h", "runs/long-3h/ident.pt", "week1")
    items, ks = _items(), (1, 5, 20)
    tile = [items[r["id"]] for r in app["items"] if r["material"] == "tile"]
    where = {p["id"]: p["building_key"] for p in tile}

    def hits(report: dict, k: int) -> list[bool]:
        rank = {r["id"]: r["rank"] for r in report["items"]}
        return [rank[i] <= k for i in where]

    def score(report: dict) -> dict:
        out = {}
        for k in ks:
            h = hits(report, k)
            lo, hi = by_building(h, list(where.values()))
            out[str(k)] = {"hits": sum(h), "n": len(h), "rate": round(sum(h) / len(h), 4), "lo": lo, "hi": hi}
        return out

    five, places, recorded = dict(zip(where, hits(app, 5))), {}, {k: {"n": 0, "five": 0} for k in ("there", "elsewhere")}
    for p in tile:
        same = any(place.names(p["building"], t) for pid in p["patterns"] for t in _texts(pid))
        for row in (places.setdefault(p["building_key"], {"building": credit(p)["place"], "n": 0, "five": 0}),
                    recorded["there" if same else "elsewhere"]):
            row["n"] += 1; row["five"] += five[p["id"]]
    study = json.loads((paths.RUNS / "study/study.json").read_text(encoding="utf-8"))
    effects = [{"effect": r["off"][0], **{k: round(r["compare"][k], 4) for k in ("diff", "lo", "hi", "five")}} for r in study["runs"] if r["off"]]
    return {
        "at": app["at"][:10], "n": len(tile), "photos": len({p["photo"] for p in tile}), "buildings": len(places),
        "scores": [score(app), score(baseline)], "gap": compare(app, baseline, where, 5),
        "earlier": {"at": computer["at"][:10], **{str(k): sum(hits(computer, k)) for k in ks}},
        # whether the catalogue has the panel's pattern in the photo's own building: its drawing may come from that very wall
        "recorded": recorded, "where": sorted(places.values(), key=lambda x: (-x["n"], x["building"])),
        "not_sure": {side: {k: app["not_sure"][side][k] for k in ("hits", "n")} for side in ("library", "other")},
        "effects": sorted(effects, key=lambda e: e["diff"]),
        "noise": {k: round(study["noise"][k], 4) for k in ("n", "diff", "lo", "hi")}, "full_five": study["runs"][0]["compare"]["five"],
        "speed": _speed(),
    }


def _picture(img: np.ndarray, name: str) -> str:
    Image.fromarray(img).save(paths.RESULTS / name, quality=82, method=6)
    return name


def _seen(p: dict, longest: int) -> np.ndarray:
    """The frame of a photo, straightened as the app does it."""
    return phone.view(load_photo(paths.PHOTOS / p["file"], longest=phone.RECIPE["keep"]), p["corners"], longest)


def _name(p: dict) -> str:
    return p["id"].replace("#", "-")


def pairs(items: dict) -> list[dict]:
    """The middle of a few real photos, each beside three fake photos of the same pattern, which are the network's own
    size, 160 px."""
    import torch
    from khatem.fakes import Fakes
    fk, rows = Fakes(paths.MAPS, device="cpu"), []
    for n, (i, picked) in enumerate(PAIRS.items()):
        p = items[i]
        if p["side"] != "validation":
            raise ValueError(f"{i} is not on the validation side")
        v = _seen(p, 1000)
        h, w = v.shape[:2]; s = min(h, w) // 2; y, x = (h - s) // 2, (w - s) // 2   # half the frame: a scale the fakes have too
        real = np.asarray(Image.fromarray(v[y:y + s, x:x + s]).resize((320, 320), Image.Resampling.LANCZOS))
        torch.manual_seed(n)
        fake = fk.batch(np.full(20, fk.ids.index(p["patterns"][0])), np.random.default_rng(n))[list(picked)]
        fake = (fake.permute(0, 2, 3, 1).numpy() * 255).round().astype(np.uint8)
        rows.append({"pattern": p["patterns"][0], "photo": _picture(real, f"{_name(p)}.webp"), "credit": credit(p),
                     "fakes": [_picture(f, f"{_name(p)}-fake-{j + 1}.webp") for j, f in enumerate(fake)]})
    return rows


def misses(items: dict) -> list[dict]:
    """Every tile wall of the final test whose pattern wasn't in the first five, the nearest miss first."""
    rows = [r for r in _report("phone", "phone", "final")["items"] if r["material"] == "tile" and r["rank"] > 5]
    return [{"photo": _picture(_seen(items[r["id"]], 480), f"{_name(items[r['id']])}.webp"), "credit": credit(items[r["id"]]),
             "patterns": items[r["id"]]["patterns"], "rank": r["rank"], "guess": r["guesses"][0]}
            for r in sorted(rows, key=lambda r: r["rank"])]


def build() -> dict:
    out = numbers()   # first: without a final test nothing is written
    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    items = _items()
    out |= {"pairs": pairs(items), "misses": misses(items)}
    phone._write(paths.RESULTS / "results.json", out)
    (paths.RESULTS / "CREDIT.txt").write_text(CREDIT, encoding="utf-8")
    keep = {x["photo"] for x in out["pairs"] + out["misses"]} | {f for x in out["pairs"] for f in x["fakes"]}
    for old in paths.RESULTS.glob("*.webp"):   # pictures of an earlier run don't stay on the site
        if old.name not in keep:
            old.unlink()
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        r = build()
    except ValueError as e:
        raise SystemExit(str(e))
    for name, s in zip(("Khatem", "DINOv2"), r["scores"]):
        print(name, *(f"first {k}: {s[k]['hits']} of {s[k]['n']} ({s[k]['lo']:.0%} to {s[k]['hi']:.0%})" for k in s), sep="  ")
    print(f"{paths.RESULTS}: {len(r['misses'])} misses, {sum(f.stat().st_size for f in paths.RESULTS.iterdir()) / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
