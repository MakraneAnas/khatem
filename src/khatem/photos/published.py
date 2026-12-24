"""The photo set as it is published: research/photoset.json holds the labels, and links to the photos instead of the photos.

`write` makes that file from data/photos. `restore` makes data/photos from it, so that anyone can repeat the scores: it
fetches the photos from Wikimedia Commons, one every five seconds. It stops where data/photos has labels or photos of its own.
"""
import argparse
import hashlib
import json
import re

from khatem import library, paths
from khatem.photos import commons

ABOUT = ("The photo set behind Khatem's scores. An item is a frame around one pattern on an openly licensed photo of Wikimedia "
         "Commons: four corners, as shares of the photo's width and height, or null for the whole photo. Labelled by hand, with the "
         f"names of the {library.CREDIT}. The labels are under that licence too; each photo keeps its own.")
ITEM = ("id", "corners", "status", "patterns", "material", "building", "building_key", "side")
PHOTO = ("title", "page", "url", "mime", "width", "height", "licence", "artist")
FROM_PHOTO = ("licence", "artist", "page")
MAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")   # some authors give theirs beside their name


def write():
    items = json.loads((paths.PHOTOS / "photoset.json").read_text(encoding="utf-8"))["items"]
    rows, photos = {r["id"]: r for r in commons._read(paths.PHOTOS / "candidates.jsonl")}, {}
    for i in items:
        data = (paths.PHOTOS / i["file"]).read_bytes()
        photo = {k: rows[i["photo"]][k] for k in PHOTO}
        photos[i["photo"]] = {**photo, "artist": MAIL.sub("[address on the photo's page]", photo["artist"]),
                              "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    line = lambda x: json.dumps(x, ensure_ascii=False)   # one item or photo a line, so that a change shows as one
    (paths.RESEARCH / "photoset.json").write_text(
        f'{{"about": {line(ABOUT)},\n"items": [\n' + ",\n".join(line({k: i[k] for k in ITEM}) for i in items)
        + '\n],\n"photos": {\n' + ",\n".join(f"{line(k)}: {line(p)}" for k, p in sorted(photos.items())) + "\n}}\n", encoding="utf-8", newline="\n")
    print(f"research/photoset.json: {len(items)} items on {len(photos)} photos")


def restore():
    got, out = json.loads((paths.RESEARCH / "photoset.json").read_text(encoding="utf-8")), paths.PHOTOS
    photos, listed = got["photos"], out / "candidates.jsonl"
    if (out / "labels.jsonl").exists() or {r["id"] for r in commons._read(listed)} - set(photos):
        raise SystemExit(f"{out} has photos or labels of its own. Move it away first: restoring would mix them with these.")
    out.mkdir(parents=True, exist_ok=True)
    rows = [{"id": k, **{f: p[f] for f in PHOTO}} for k, p in photos.items()]
    commons._write(listed, rows)
    raw = {r["id"]: f"raw/{commons.file_name(r)}" for r in rows}
    todo = [k for k in photos if not (out / raw[k]).exists()]
    if todo:
        print(f"Fetching {len(todo)} photos from Wikimedia Commons, {sum(photos[k]['bytes'] for k in todo) / 1e6:.0f} MB in about "
              f"{len(todo) * commons.FILE_GAP / 60:.0f} minutes", flush=True)
        commons.download_or_stop(out)
    gone = [k for k in photos if not (out / raw[k]).exists()]
    changed = [k for k in photos if k not in gone and hashlib.sha256((out / raw[k]).read_bytes()).hexdigest() != photos[k]["sha256"]]
    items = []
    for i in got["items"]:
        photo, n = i["id"].split("#")
        if photo not in gone:
            items.append({**i, "photo": photo, "item": int(n), "file": raw[photo], **{k: photos[photo][k] for k in FROM_PHOTO}})
    (out / "photoset.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} of {len(got['items'])} items are ready to score")
    for what, ids in (("no longer there, so its items are left out", gone), ("not the file that was scored, so its answer may differ", changed)):
        for k in ids:
            print(f"  {photos[k]['page']}: {what}")


def main():
    p = argparse.ArgumentParser(prog="python -m khatem.photos.published")
    p.add_argument("command", choices=("write", "restore"))
    {"write": write, "restore": restore}[p.parse_args().command]()


if __name__ == "__main__":
    main()
