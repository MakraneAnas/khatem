"""Wikimedia Commons: candidate photos with their licences, and their download.

Requests go one at a time, 1 second apart, with a generic User-Agent and no personal details.
"""
import argparse
import hashlib
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from khatem import paths
from khatem.photos.load import TooSmall, load_photo

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "khatem-research/0.1 (non-commercial study of geometric patterns)"
NEAR = 6         # bits: closer hashes are the same photo
SIZE_MB = 1.1    # one photo as Commons sends it, 1920 px wide: 681 of them took 742.6 MB on 9 Dec 2026
FILE_GAP = 5.0   # seconds between photo files: upload.wikimedia.org answered 429 at one a second
NOT_PHOTOS = re.compile(r"grammar of ornament|owen jones|bourgoin|\bpaintings?\b|\bengravings?\b|\bdrawings?\b|"
                        r"\billustrations?\b|\blithographs?\b|\bwatercolou?rs?\b|\bsvg\b", re.I)
COLOURS = {"black", "white", "grey", "gray", "red", "orange", "yellow", "green", "blue", "turquoise", "purple", "violet",
           "pink", "brown", "beige", "gold", "golden", "silver", "dark", "light", "multicolored", "multicoloured", "and"}
_IN_ART = re.compile(r"^(.*?)\bin art\b", re.I)
_PREFIX = re.compile(r"^(File|Category):", re.I)
NOT_A_PHOTO = "not a photo: a print, drawing or painting"
_last = 0.0


def not_photo(texts: list[str]) -> bool:
    """Prints, drawings and paintings, by their titles and categories.

    "X in art" is art unless X is only colours: zellij photos are filed in "Blue, green, white in art" too.
    """
    for text in texts:
        t = _PREFIX.sub("", text)
        if NOT_PHOTOS.search(t):
            return True
        m = _IN_ART.search(t)
        if m and not set(re.findall(r"[a-z]+", m.group(1).lower())) <= COLOURS:
            return True
    return False


def _texts(row: dict) -> list[str]:
    return [row.get("title", "")] + list(row.get("categories") or [])


def _wait(gap: float):
    global _last
    left = gap - (time.monotonic() - _last)
    if left > 0:
        time.sleep(left)
    _last = time.monotonic()


def _retry_after(e: urllib.error.HTTPError, attempt: int) -> int:
    try:
        return max(1, int(e.headers.get("Retry-After", "")))
    except ValueError:
        return 5 * (attempt + 1)


def _open(url: str, gap: float = 1.0) -> bytes:
    for attempt in range(3):
        _wait(gap)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(_retry_after(e, attempt))
    raise RuntimeError("unreachable")


def _get(params: dict) -> dict:
    """One API request with maxlag=5; waits while the servers lag."""
    q = {**params, "format": "json", "maxlag": 5}
    for attempt in range(5):
        data = json.loads(_open(API + "?" + urllib.parse.urlencode(q)))
        err = data.get("error")
        if not err:
            return data
        if err.get("code") != "maxlag":
            raise RuntimeError(f"Commons API: {err.get('info', err)}")
        time.sleep(5 * (attempt + 1))
    raise RuntimeError("Commons kept answering 'maxlag': try again later")


def _fetch(url: str) -> bytes:
    """A file from upload.wikimedia.org. maxlag is an API parameter, so files get only the User-Agent and the spacing."""
    return _open(url, gap=FILE_GAP)


def free_licence(short_name: str) -> bool:
    s = " ".join((short_name or "").lower().replace("-", " ").replace("_", " ").split())
    words = s.split()
    if not s or "nc" in words or "nd" in words:
        return False
    if s in ("cc0", "cc0 1.0", "public domain"):
        return True
    return re.fullmatch(r"cc by( sa)?( \d+(\.\d+)?( [a-z]{2,3})?)?", s) is not None


def _text(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


def parse_infos(api_json: dict) -> list[dict]:
    pages = api_json.get("query", {}).get("pages", {})
    out = []
    for p in (pages.values() if isinstance(pages, dict) else pages):
        ii = (p.get("imageinfo") or [None])[0]
        if not ii:
            continue
        meta = ii.get("extmetadata", {})
        value = lambda k: str(meta.get(k, {}).get("value", "")).strip()
        title = p["title"]
        out.append({"id": hashlib.sha1(title.encode("utf-8")).hexdigest()[:12], "title": title,
                    "page": ii.get("descriptionurl", ""), "url": ii.get("thumburl") or ii.get("url", ""),
                    "width": ii.get("width", 0), "height": ii.get("height", 0), "mime": ii.get("mime", ""),
                    "licence": value("LicenseShortName"), "artist": _text(value("Artist")),
                    "categories": [c for c in value("Categories").split("|") if c]})
    return out


def infos(titles: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(titles), 50):
        out += parse_infos(_get({"action": "query", "titles": "|".join(titles[i:i + 50]), "prop": "imageinfo",
                                 "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600,
                                 "iiextmetadatafilter": "LicenseShortName|Artist|Categories"}))
    return out


def members(category: str, depth: int) -> list[str]:
    """File titles in the category and its subcategories down to depth, without repeats."""
    start = category if category.startswith("Category:") else f"Category:{category}"
    queue, done, files, seen = [(start, 0)], set(), [], set()
    while queue:
        cat, d = queue.pop(0)
        if cat in done:
            continue
        done.add(cat)
        params = {"action": "query", "list": "categorymembers", "cmtitle": cat, "cmtype": "file|subcat", "cmlimit": 500}
        while True:
            r = _get(params)
            for m in r.get("query", {}).get("categorymembers", []):
                if m["ns"] == 6 and m["title"] not in seen:
                    seen.add(m["title"]); files.append(m["title"])
                elif m["ns"] == 14 and d < depth and not not_photo([m["title"]]):
                    queue.append((m["title"], d + 1))
            if "continue" not in r:
                break
            params = {**params, **r["continue"]}
    return files


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write(path: Path, rows: list[dict]):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, path)


def _wanted(i: dict) -> bool:
    return (free_licence(i["licence"]) and i["mime"] in ("image/jpeg", "image/png")
            and min(i["width"], i["height"]) >= 400 and "david wade" not in i["artist"].lower())


def collect(categories: list[str], depth: int, out: Path) -> int:
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    path = out / "candidates.jsonl"
    known = {r["title"] for r in _read(path)}
    titles = []
    for cat in categories:
        for t in members(cat, depth):
            if t not in known:
                known.add(t); titles.append(t)
    new = [i for i in infos(titles) if _wanted(i)]
    with open(path, "a", encoding="utf-8") as f:
        for i in new:
            f.write(json.dumps(i, ensure_ascii=False) + "\n")
    return len(new)


def dhash(img: np.ndarray) -> int:
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY) if img.ndim == 3 else img
    s = cv2.resize(g, (9, 8), interpolation=cv2.INTER_AREA).astype(np.int16)
    return int("".join("1" if b else "0" for b in (s[:, 1:] > s[:, :-1]).ravel()), 2)


def file_name(row: dict) -> str:
    return f"{row['id']}.{'png' if row['mime'] == 'image/png' else 'jpg'}"


def download(out: Path) -> int:
    out = Path(out); raw = out / "raw"; raw.mkdir(parents=True, exist_ok=True)
    path = out / "candidates.jsonl"
    rows, fetched, failed = _read(path), 0, {}
    for r in rows:
        f = raw / file_name(r)
        if f.exists() or not_photo(_texts(r)):
            continue
        try:
            data = _fetch(r["url"])
        except urllib.error.HTTPError as e:
            if e.code == 429 or not 400 <= e.code < 500:  # "too many requests" is ours, not the photo's
                raise
            failed[r["id"]] = f"HTTP {e.code}"
            continue
        part = f.with_name(f.name + ".part"); part.write_bytes(data); os.replace(part, f)
        fetched += 1
        if fetched % 50 == 0:
            print(f"  {fetched} fetched", flush=True)
    mark(out, failed)
    return fetched


def download_or_stop(out: Path) -> int:
    """download(), with a plain message when Wikimedia asks to slow down."""
    try:
        return download(out)
    except urllib.error.HTTPError as e:
        if e.code != 429:
            raise
        raise SystemExit("Wikimedia asks to slow down (HTTP 429). The files so far are kept: "
                         "run the same command again later to continue.")


def mark(out: Path, failed: dict | None = None):
    """Mark near-duplicates and unusable photos among the files on disk, fetching nothing. A candidate with no
    file is "not downloaded", or the error that stopped its download."""
    out = Path(out); raw = out / "raw"; path = out / "candidates.jsonl"
    rows, failed, seen = _read(path), failed or {}, []
    for r in rows:
        r.pop("duplicate_of", None); r.pop("unusable", None)
        if not_photo(_texts(r)):                 # never a twin either: it isn't in seen
            r["unusable"] = NOT_A_PHOTO
            continue
        f = raw / file_name(r)
        if not f.exists():
            r["unusable"] = failed.get(r["id"], "not downloaded")
            continue
        try:
            h = dhash(load_photo(f))
        except (TooSmall, OSError, ValueError, Image.DecompressionBombError) as e:
            r["unusable"] = f"{type(e).__name__}: {e}"
            continue
        twin = next((i for i, g in seen if bin(h ^ g).count("1") <= NEAR), None)
        if twin:
            r["duplicate_of"] = twin
        seen.append((r["id"], h))
    _write(path, rows)


def main():
    ap = argparse.ArgumentParser(prog="python -m khatem.photos.commons")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--category", action="append", required=True)
    c.add_argument("--depth", type=int, default=2)
    sub.add_parser("download")
    sub.add_parser("mark", help="mark near-duplicates and unusable photos among the files on disk; fetches nothing")
    a = ap.parse_args()
    out = paths.PHOTOS
    if a.cmd == "collect":
        n = collect(a.category, a.depth, out)
        rows = _read(out / "candidates.jsonl")
        todo = [r for r in rows if not (out / "raw" / file_name(r)).exists() and not not_photo(_texts(r))]
        print(f"added {n} candidates; {len(rows)} in all; {len(todo)} to download, about {len(todo) * SIZE_MB:.0f} MB")
    else:
        n = 0
        if a.cmd == "mark":
            mark(out)
        else:
            n = download_or_stop(out)
        rows = _read(out / "candidates.jsonl")
        print(f"fetched {n} files; of {len(rows)} candidates, {sum('duplicate_of' in r for r in rows)} near-duplicates "
              f"and {sum('unusable' in r for r in rows)} unusable")


if __name__ == "__main__":
    main()
