"""The final photo set and the split by building.

Photos of one building stay on the same side of the split, and validation gets about a third of the library items.
sides.json names other names of one building ("same_as"), and holds each building's side once anything has been
scored ("sides"): from then on, no item changes side.
"""
import json
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Callable

from khatem import catalogue, paths

SHARE = 1 / 3   # validation's share of the library items, then of the rest


def building_key(building: str) -> str:
    """One key however a building is spelt: no accents, case, spaces or punctuation, and doubled letters
    written once ("Mohammed" = "Mohamed"). Merging two real buildings only makes the split stricter."""
    s = "".join(ch for ch in unicodedata.normalize("NFKD", building) if not unicodedata.combining(ch))
    s = "".join(ch for ch in s.casefold() if ch.isalnum())
    return re.sub(r"([^\W\d_])\1+", r"\1", s)


def read_sides(path: Path | None) -> dict:
    """sides.json: "same_as" maps another name of a building to its name; "sides" holds the sides fixed so far."""
    data = json.loads(Path(path).read_text(encoding="utf-8")) if path and Path(path).exists() else {}
    return {"same_as": dict(data.get("same_as") or {}), "sides": dict(data.get("sides") or {})}


def keys(same_as: dict[str, str]) -> Callable[[str], str]:
    """A building's key, the same for each of its names in "same_as"."""
    alias = {building_key(a): building_key(b) for a, b in same_as.items()}
    return lambda building: alias.get(building_key(building), building_key(building))


def assign(library: Counter, other: Counter, fixed: dict[str, str]) -> dict[str, str]:
    """Each building's side. A fixed side never changes. The other buildings go, largest first, to the side further
    below its share: of the library items, then, for buildings with none, of the other items."""
    sides = {k: fixed[k] for k in set(library) | set(other) if k in fixed}
    for counts, todo in ((library, [k for k in library if k not in sides]),
                         (other, [k for k in other if k not in sides and k not in library])):
        total, held = sum(counts.values()), Counter()
        for k, s in sides.items():
            held[s] += counts[k]
        for k in sorted(todo, key=lambda k: (-counts[k], k)):
            s = "validation" if total * SHARE - held["validation"] > total * (1 - SHARE) - held["test"] else "test"
            sides[k] = s
            held[s] += counts[k]
    return sides


def fix_sides(items: list[dict], path: Path):
    """Write each building's side to sides.json for good, once anything is scored: from then on no item changes
    side. A photo set that puts a building on another side than the one fixed is refused."""
    book = read_sides(path)
    key = lambda i: i.get("building_key") or building_key(i["building"])
    clash = sorted({i["building"] for i in items if book["sides"].get(key(i), i["side"]) != i["side"]})
    if clash:
        raise ValueError(f"photoset.json puts {', '.join(clash)} on another side than sides.json fixed: "
                         "run python -m khatem.photos.split again")
    new = {key(i): i["side"] for i in items if key(i) not in book["sides"]}
    if new:
        book["sides"].update(new)
        _write_json(Path(path), book)


def _write_json(path: Path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def _jsonl(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def latest(rows: list[dict]) -> dict[tuple[str, int], dict]:
    """The last label of each (photo, item), in the order each first appears. A label from before frames
    existed has no item or corners: it is item 0, the whole photo."""
    out = {}
    for r in rows:
        r = {**r, "item": r.get("item", 0), "corners": r.get("corners")}
        out[(r["photo"], r["item"])] = r
    return out


def finalize(labels: Path, candidates: Path, library_ids: set[str], out: Path, cap: int = 3,
             building_cap: int = 12, sides: Path | None = None) -> dict:
    """The photo set: one entry per labelled item (a frame, or item 0 the whole photo); the last label of each
    (photo, item) wins. Library items come first, then the rest, each in (photo id, item) order, and that order
    decides who is capped: at most `cap` kept items share one sorted list of patterns, then at most `building_cap`
    kept items come from one building. A dropped item uses no place under either cap. `sides` is sides.json: its
    other names of one building, and the sides fixed so far (see `assign`)."""
    book = read_sides(sides)
    key_of = keys(book["same_as"])
    cands = {c["id"]: c for c in _jsonl(candidates)}
    last = latest(_jsonl(labels))
    labelled = {pid for pid, _ in last}
    counts = dict.fromkeys(("labelled", "photos", "unlabelled", "duplicates", "unusable", "unknown", "skipped",
                            "unsure", "outside_1335", "capped", "building_capped", "library", "not_in_library",
                            "no_pattern", "validation", "test", "library_validation", "library_test"), 0)
    counts["labelled"], counts["photos"] = len(last), len(labelled)
    counts["unlabelled"] = sum(c not in labelled for c in cands)
    usable = []
    for pid, n in sorted(last):
        lab, c = last[(pid, n)], cands.get(pid)
        if c is None:
            counts["unknown"] += 1; continue
        if "duplicate_of" in c:
            counts["duplicates"] += 1; continue
        if "unusable" in c:
            counts["unusable"] += 1; continue
        status = lab["status"]
        if status in ("skip", "unsure"):
            counts["skipped" if status == "skip" else "unsure"] += 1; continue
        pats = [p for p in lab.get("patterns", []) if p in library_ids] if status == "library" else []
        if status == "library" and not pats:
            status = "not_in_library"; counts["outside_1335"] += 1
        usable.append((pid, n, lab, c, status, pats))
    shared, per_building, kept = {}, {}, []
    for pid, n, lab, c, status, pats in sorted(usable, key=lambda u: u[4] != "library"):   # stable: library first
        key = tuple(sorted(pats))
        if status == "library" and shared.get(key, 0) >= cap:
            counts["capped"] += 1; continue
        b = key_of(lab["building"])
        if per_building.get(b, 0) >= building_cap:
            counts["building_capped"] += 1; continue
        if status == "library":
            shared[key] = shared.get(key, 0) + 1
        per_building[b] = per_building.get(b, 0) + 1
        kept.append((pid, n, lab, c, status, pats, b))
    side_of = assign(Counter(u[6] for u in kept if u[4] == "library"), Counter(u[6] for u in kept if u[4] != "library"),
                     book["sides"])
    items = []
    for pid, n, lab, c, status, pats, b in sorted(kept, key=lambda u: u[:2]):
        s = side_of[b]
        items.append({"id": f"{pid}#{n}", "photo": pid, "item": n, "corners": lab["corners"],
                      "file": f"raw/{pid}.{'png' if c.get('mime') == 'image/png' else 'jpg'}",
                      "status": status, "patterns": pats, "material": lab.get("material", "tile"),
                      "building": lab["building"], "building_key": b, "side": s, "licence": c.get("licence", ""),
                      "artist": c.get("artist", ""), "page": c.get("page", "")})
        counts[status] += 1; counts[s] += 1
        if status == "library":
            counts[f"library_{s}"] += 1
    result = {"items": items, "counts": counts}
    out = Path(out)
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, out)
    return result


def main():
    got = finalize(paths.PHOTOS / "labels.jsonl", paths.PHOTOS / "candidates.jsonl",
                   set(catalogue.mediterranean_ids()), paths.PHOTOS / "photoset.json", sides=paths.PHOTOS / "sides.json")
    print(", ".join(f"{k} {v}" for k, v in got["counts"].items()))


if __name__ == "__main__":
    main()
