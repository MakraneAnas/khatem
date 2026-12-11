"""Where and when the Tiling Database's sources record each pattern, with a point for the map.

records(pid)          -> every placed record of the pattern, oldest first, undated ones last
point(place, region)  -> [lat, lon] of the gazetteer place the text names, in the record's own region, or None
gazetteer()           -> (name, lat, lon, region) rows of src/khatem/gazetteer.csv

The gazetteer was typed by hand on 11 December 2026: the places named by at least two records of the
1,335 patterns, and the atlas's places. A record that names no place it holds stays off the map:
a record never gets a point by guess. Records: Tiling Database, Brian Wichmann, MIT Libraries and
Aga Khan Documentation Center, CC BY-NC-SA 2.0.
"""
import csv
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from khatem import paths
from khatem.photos.place import words

GAZETTEER = Path(__file__).with_name("gazetteer.csv")

BOXES = {  # each region's (south, north, west, east), in degrees, a little wider than its countries
    "Egypt": (22, 32, 24.5, 37), "Morocco": (27, 36, -13.5, -1), "Spain": (35.9, 43.9, -9.4, 4.4),
    "Portugal": (36.9, 42.2, -9.6, -6.1), "Turkey": (35.8, 42.2, 25.6, 44.9), "Iran": (25, 39.8, 44, 63.4),
    "Central Asia": (29.3, 45.6, 44.7, 80.3), "India and Pakistan": (6, 37.1, 60.8, 97.5),
    "Italy": (36.6, 47.1, 6.6, 18.6), "Syria": (32.3, 37.4, 35.6, 42.4), "Iraq": (29, 37.4, 38.7, 48.6),
    "France": (41.3, 51.1, -5.2, 9.6), "Tunisia": (30.2, 37.6, 7.5, 11.6), "Algeria": (18.9, 37.2, -8.7, 12),
    "Palestine, Israel, Jordan": (29.1, 33.4, 34.2, 39.3), "Lebanon": (33, 34.7, 35.1, 36.7),
    "Greece": (34.8, 41.8, 19.3, 29.7), "Cyprus": (34.5, 35.7, 32.2, 34.6), "Croatia": (42.3, 46.6, 13.4, 19.5),
    "Albania": (39.6, 42.7, 19.2, 21.1), "Libya": (19.5, 33.2, 9.3, 25.2), "Balkans": (39, 47, 13, 30),
    "other Europe": (35, 71.5, -25, 45), "other": (-90, 90, -180, 180), "unknown": (-90, 90, -180, 180),
}


@lru_cache(maxsize=1)
def gazetteer() -> list:
    with open(GAZETTEER, encoding="utf-8", newline="") as f:
        return [(r["name"], float(r["lat"]), float(r["lon"]), r["region"]) for r in csv.DictReader(f)]


@lru_cache(maxsize=1)
def _names() -> list:
    return [(tuple(words(name)), lat, lon, region) for name, lat, lon, region in gazetteer()]


def point(place: str, region: str):
    """The gazetteer place of the same region whose words appear in a row in the text: the longest name first,
    then the one named first. None when it names none, such as a country alone or "No location"."""
    w, best = words(place), None
    for name, lat, lon, reg in _names():
        if reg != region:
            continue
        n = len(name)
        at = next((i for i in range(len(w) - n + 1) if tuple(w[i:i + n]) == name), None)
        if at is not None:
            key = (n, sum(map(len, name)), -at)
            if best is None or key > best[0]:
                best = (key, [lat, lon])
    return best[1] if best else None


def split(text: str) -> tuple:
    """(place, note): the first sentence of a record's place text, and the rest. "St. Mark's" is not a sentence."""
    m = re.search(r"(?<=[a-z)]{3})\.\s+", text)
    return (text[:m.start()], text[m.end():].strip()) if m else (text.rstrip(". "), "")


@lru_cache(maxsize=1)
def _located() -> dict:
    by = defaultdict(list)
    with open(paths.RESEARCH / "data/located.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            by[r["id"]].append(r)
    return by


def records(pid: str) -> list:
    """Every placed record of the pattern, whether or not it is in the Mediterranean, sorted by first year,
    undated ones last in file order. Each is {place, note, region, culture, years, date, at}."""
    out = []
    for r in _located().get(pid, []):
        place, note = split(r["place"])
        y0 = int(float(r["y0"])) if r["y0"] else None
        y1 = int(float(r["y1"])) if r["y1"] else y0
        out.append({"place": place, "note": note, "region": r["region"], "culture": r["culture"],
                    "years": [y0, y1] if y0 is not None else None, "date": r["date"], "at": point(place, r["region"])})
    return sorted(out, key=lambda x: (x["years"] is None, x["years"][0] if x["years"] else 0))
