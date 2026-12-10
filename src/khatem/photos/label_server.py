"""The labelling page and its API, on 127.0.0.1 only.

Labelling never uses Khatem's own network: only the library filters, the library's own place records and the
off-the-shelf model's suggestions. Every save is appended to labels.jsonl. A label belongs to an item of a photo:
a frame of four corners around one pattern, or item 0 without corners, the whole photo. The last label of each
item wins.
"""
import argparse
import json
import re
import threading
from collections import OrderedDict
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import cv2
from PIL import Image

from khatem import paths
from khatem.photos import frame, place, split
from khatem.photos.load import TooSmall, load_photo

STATUSES = ("library", "not_in_library", "no_pattern", "unsure", "skip")
MATERIALS = ("tile", "other")
THUMB = re.compile(r"[A-Za-z0-9_\-]+\.png")
PATCH_SIDE = 320
UNREADABLE = (TooSmall, OSError, ValueError, Image.DecompressionBombError)


def _jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def latest_labels(photos: Path) -> list[dict]:
    """The last label of each item, each with its item number and corners."""
    return list(split.latest(_jsonl(Path(photos) / "labels.jsonl")).values())


class Store:
    def __init__(self, photos: Path, library: Path, suggest=None):
        self.photos, self.library, self.suggest = Path(photos), Path(library), suggest
        index = json.loads((self.library / "index.json").read_text(encoding="utf-8"))
        self.ids = {e["id"] for e in index}
        self.places = place.Places(index)
        self.ranks = {}                                  # photo id -> its place rank, computed once
        self.loaded = OrderedDict()                      # the last few photos loaded, for patches and suggestions
        self.lock, self.load_lock = threading.Lock(), threading.Lock()

    def candidates(self) -> list[dict]:
        return _jsonl(self.photos / "candidates.jsonl")

    def candidate(self, photo) -> dict | None:
        return next((c for c in self.candidates() if c["id"] == photo), None) if isinstance(photo, str) else None

    def raw(self, c: dict) -> Path:
        return self.photos / "raw" / f"{c['id']}.{'png' if c.get('mime') == 'image/png' else 'jpg'}"

    def photo(self, c: dict):
        """The upright photo as load_photo loads it: corners are fractions of this one."""
        with self.load_lock:
            if c["id"] in self.loaded:
                self.loaded.move_to_end(c["id"])
                return self.loaded[c["id"]]
        img = load_photo(self.raw(c))
        with self.load_lock:
            self.loaded[c["id"]] = img
            while len(self.loaded) > 4:
                self.loaded.popitem(last=False)
        return img

    def rank(self, c: dict) -> dict:
        r = self.ranks.get(c["id"])
        if r is None:
            r = self.ranks[c["id"]] = self.places.rank(place.text(c))
        return r

    def queue(self) -> list[dict]:
        """Usable photos with no label: documented buildings first, then the same city, the same region and the rest.
        Within each, the buildings (or else the first categories) take turns, so no one building fills the start."""
        done = {r["photo"] for r in latest_labels(self.photos)}
        tiers = ({}, {}, {}, {})
        for c in self.candidates():
            if c["id"] in done or "duplicate_of" in c or "unusable" in c or not self.raw(c).exists():
                continue
            r = self.rank(c)
            best = min(r["tiers"].values(), default=3)
            group = r["building"][0] if best == 0 and r["building"] else next(iter(c.get("categories") or []), None)
            tiers[best].setdefault(group, []).append(c)
        out = []
        for groups in tiers:
            lists = list(groups.values())
            for i in range(max(map(len, lists), default=0)):
                out += [g[i] for g in lists if i < len(g)]
        return out

    def suggestions(self) -> dict:
        f = self.photos / "suggestions.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}

    def frame_of(self, c: dict, corners) -> tuple[list | None, str | None]:
        """The frame in order, or None for the whole photo; else the reason it can't be used on this photo."""
        if corners is None:
            return None, None
        if not self.raw(c).exists():
            return None, "the photo's file is not downloaded yet"
        try:
            h, w = self.photo(c).shape[:2]
        except UNREADABLE as e:
            return None, f"the photo cannot be read: {e}"
        reason = frame.check(corners, w, h)
        return (None, reason) if reason else (frame.order(corners), None)

    def building_items(self, name: str) -> int:
        """The library items labelled so far from this building, however it is spelt and under any name sides.json
        gives it: the split fills a building's twelve places with its library items first."""
        key_of = split.keys(split.read_sides(self.photos / "sides.json")["same_as"])
        key = key_of(name)
        return sum(r["status"] == "library" and key_of(r.get("building") or "") == key
                   for r in latest_labels(self.photos)) if split.building_key(name) else 0

    def check(self, body) -> tuple[dict | None, str | None]:
        if not isinstance(body, dict):
            return None, "the body must be a JSON object"
        photo, status = body.get("photo"), body.get("status")
        c = self.candidate(photo)
        if not c:
            return None, f"unknown photo {photo!r}"
        if status not in STATUSES:
            return None, f"unknown status {status!r}"
        item = body.get("item", 0)
        if not isinstance(item, int) or isinstance(item, bool) or item < 0:
            return None, "the item must be a whole number, 0 or more"
        corners, err = self.frame_of(c, body.get("corners"))
        if err:
            return None, err
        if item > 0 and corners is None:
            return None, "only item 0 may be the whole photo: frame this pattern"
        material = body.get("material", "tile")
        if material not in MATERIALS:
            return None, f"unknown material {material!r}"
        building = str(body.get("building") or "").strip()
        if status != "skip" and not building:
            return None, "the building is missing"
        pats = body.get("patterns") or []
        if not isinstance(pats, list) or not all(isinstance(p, str) for p in pats):
            return None, "patterns must be a list of pattern ids"
        if status == "library":
            if not pats:
                return None, "an 'In the library' label needs at least one pattern"
            unknown = [p for p in pats if p not in self.ids]
            if unknown:
                return None, f"not in the library: {', '.join(unknown)}"
        else:
            pats = []
        return {"photo": photo, "item": item, "corners": corners, "status": status, "patterns": list(dict.fromkeys(pats)),
                "material": material, "building": building,
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}, None

    def append(self, rec: dict):
        with self.lock, open(self.photos / "labels.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


class Handler(BaseHTTPRequestHandler):
    server_version = "khatem-label/0.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, code: int = 200):
        self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _missing(self):
        self._json({"error": "not found"}, 404)

    def _patch(self, st: Store, c: dict | None, query: str):
        if not c or not st.raw(c).exists():
            return self._missing()
        try:
            v = [float(x) for x in parse_qs(query).get("c", [""])[0].split(",")]
        except ValueError:
            v = []
        corners = [v[i:i + 2] for i in range(0, 8, 2)] if len(v) == 8 else None
        corners, err = st.frame_of(c, corners) if corners else (None, frame.MESSAGE)
        if err:
            return self._json({"error": err}, 400)
        img = st.photo(c)
        size = frame.shape(corners, img.shape[1], img.shape[0], longest=PATCH_SIDE)
        bgr = cv2.cvtColor(frame.straighten(img, corners, size), cv2.COLOR_RGB2BGR)
        self._send(200, cv2.imencode(".png", bgr)[1].tobytes(), "image/png")

    def do_GET(self):
        st, u = self.server.store, urlsplit(self.path)
        path = u.path
        if path == "/":
            return self._send(200, resources.files("khatem.photos").joinpath("label.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/api/queue":
            return self._json(st.queue())
        if path == "/api/library":
            return self._send(200, (st.library / "index.json").read_bytes(), "application/json; charset=utf-8")
        if path == "/api/labels":
            return self._json(latest_labels(st.photos))
        if path == "/api/building":
            return self._json({"items": st.building_items(parse_qs(u.query).get("name", [""])[0])})
        if path.startswith("/api/place/"):
            c = st.candidate(unquote(path[len("/api/place/"):]))
            return self._json(st.rank(c)) if c else self._missing()
        if path.startswith("/api/patch/"):
            return self._patch(st, st.candidate(unquote(path[len("/api/patch/"):])), u.query)
        if path.startswith("/api/suggest/"):
            return self._json(st.suggestions().get(unquote(path[len("/api/suggest/"):]), []))
        if path.startswith("/photo/"):
            c = st.candidate(unquote(path[len("/photo/"):]))
            if not c or not st.raw(c).exists():
                return self._missing()
            return self._send(200, st.raw(c).read_bytes(), "image/png" if c.get("mime") == "image/png" else "image/jpeg")
        if path.startswith("/thumbs/"):
            name = path[len("/thumbs/"):]
            f = st.library / "thumbs" / name
            if not THUMB.fullmatch(name) or not f.is_file():
                return self._missing()
            return self._send(200, f.read_bytes(), "image/png")
        self._missing()

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/api/label", "/api/suggest"):
            return self._missing()
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self._json({"error": "the body is not JSON"}, 400)
        st = self.server.store
        if path == "/api/suggest":
            if st.suggest is None:
                return self._json({"error": "this server has no suggester"}, 503)
            c = st.candidate(body.get("photo")) if isinstance(body, dict) else None
            if not c or not st.raw(c).exists():
                return self._missing()
            corners, err = st.frame_of(c, body.get("corners"))
            if err:
                return self._json({"error": err}, 400)
            return self._json(st.suggest(frame.patch(st.photo(c), corners)))
        rec, err = st.check(body)
        if err:
            return self._json({"error": err}, 400)
        st.append(rec)
        self._json(rec)


def make_server(port: int, photos: Path, library: Path, suggest=None) -> ThreadingHTTPServer:
    """`suggest` takes an RGB patch and returns [[pattern id, score], ...]; without it, frames get no suggestions."""
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.store = Store(photos, library, suggest)
    return srv


def main():
    ap = argparse.ArgumentParser(prog="python -m khatem.photos.label_server")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--photos", type=Path, default=paths.PHOTOS)
    ap.add_argument("--library", type=Path, default=paths.LIBRARY)
    a = ap.parse_args()
    from khatem import baseline
    try:
        suggest = baseline.patch_suggester()
    except FileNotFoundError:
        suggest = None
        print("No DINOv2 references yet (python -m khatem.baseline refs): frames get no suggestions.", flush=True)
    srv = make_server(a.port, a.photos, a.library, suggest)
    print(f"Labelling page on http://localhost:{a.port} (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
