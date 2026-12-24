import io
import json
import urllib.error
import numpy as np
import pytest
from PIL import Image
from khatem import paths
from khatem.photos import commons, published


def jpeg(seed):
    buf = io.BytesIO(); Image.fromarray(np.random.default_rng(seed).integers(0, 255, (400, 420, 3), np.uint8)).save(buf, "JPEG"); return buf.getvalue()

@pytest.fixture
def scored(tmp_path, monkeypatch):
    """The labeller's folder, published, then a stranger's empty one. Commons serves the labeller's files."""
    mine, theirs, files = tmp_path / "mine", tmp_path / "theirs", {f"https://up/{p}.jpg": jpeg(i) for i, p in enumerate("abc")}
    (mine / "raw").mkdir(parents=True)
    rows = [{"id": p, "title": f"File:{p}.jpg", "page": f"https://commons/{p}", "url": f"https://up/{p}.jpg", "width": 420, "height": 400,
             "mime": "image/jpeg", "licence": "CC BY-SA 4.0", "artist": f"Author {p}", "categories": ["Zellij"]} for p in "abcz"]
    items = [{"id": f"{p}#{n}", "photo": p, "item": n, "corners": c, "file": f"raw/{p}.jpg", "status": s, "patterns": pats, "material": "tile",
              "building": "Dar Batha", "building_key": "darbatha", "side": "test", "licence": "CC BY-SA 4.0", "artist": f"Author {p}",
              "page": f"https://commons/{p}"} for p, n, c, s, pats in (("a", 0, None, "library", ["data5/J09A"]),
              ("a", 1, [[0, 0], [1, 0], [1, 1], [0, 1]], "no_pattern", []), ("b", 0, None, "library", ["data5/J09C"]), ("c", 0, None, "no_pattern", []))]
    for p, url in zip("abc", files): (mine / "raw" / f"{p}.jpg").write_bytes(files[url])
    (mine / "candidates.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (mine / "photoset.json").write_text(json.dumps({"items": items, "counts": {}}), encoding="utf-8")
    (mine / "labels.jsonl").write_text(json.dumps({"photo": "a", "at": "2026-12-10T19:09:20+00:00", "note": "tired"}) + "\n", encoding="utf-8")
    monkeypatch.setattr(paths, "RESEARCH", tmp_path); monkeypatch.setattr(paths, "PHOTOS", mine); published.write()
    monkeypatch.setattr(paths, "PHOTOS", theirs); monkeypatch.setattr(commons, "_fetch", lambda url: files[url])
    return mine, theirs, files, items

def read(folder): return json.loads((folder / "photoset.json").read_text(encoding="utf-8"))["items"]

def test_a_restored_photo_set_is_the_one_that_was_scored(scored, capsys):
    mine, theirs, _, items = scored
    published.restore()
    assert read(theirs) == items
    assert all((theirs / "raw" / f"{p}.jpg").read_bytes() == (mine / "raw" / f"{p}.jpg").read_bytes() for p in "abc")
    assert "3 photos" in capsys.readouterr().out
    published.restore()   # again, after a stop halfway: nothing to do
    assert read(theirs) == items

def test_only_what_a_score_needs_is_published(scored):
    text = (paths.RESEARCH / "photoset.json").read_text(encoding="utf-8"); got = json.loads(text)
    assert set(got["photos"]) == set("abc") and "tired" not in text and "2026-12-10T" not in text   # neither the other candidates nor the labels' log
    assert got["photos"]["a"]["artist"] == "Author a" and got["photos"]["a"]["licence"] == "CC BY-SA 4.0" and got["photos"]["a"]["page"].startswith("https://")

def test_an_authors_address_stays_on_wikimedia_commons(scored, monkeypatch):
    rows = scored[0] / "candidates.jsonl"
    rows.write_text(rows.read_text(encoding="utf-8").replace("Author a", "Author a, mail me (a.b@post.example.org) to use it"), encoding="utf-8")
    monkeypatch.setattr(paths, "PHOTOS", scored[0]); published.write()
    text = (paths.RESEARCH / "photoset.json").read_text(encoding="utf-8")
    assert "@" not in text and "Author a, mail me ([address on the photo's page]) to use it" in text

def test_the_published_set_names_its_source_and_licence(scored):
    about = json.loads((paths.RESEARCH / "photoset.json").read_text(encoding="utf-8"))["about"]
    assert "Tiling Database, Brian Wichmann" in about and "CC BY-NC-SA 2.0" in about

def test_restoring_never_touches_labels_or_photos_of_your_own(scored):
    _, theirs, _, _ = scored
    theirs.mkdir(); (theirs / "labels.jsonl").write_text("mine", encoding="utf-8")
    with pytest.raises(SystemExit, match="of its own"): published.restore()
    assert [f.name for f in theirs.iterdir()] == ["labels.jsonl"] and (theirs / "labels.jsonl").read_text(encoding="utf-8") == "mine"
    (theirs / "labels.jsonl").unlink(); (theirs / "candidates.jsonl").write_text(json.dumps({"id": "z"}) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="of its own"): published.restore()   # it would fetch those too

def test_a_photo_that_is_gone_or_changed_is_named(scored, monkeypatch, capsys):
    _, theirs, files, items = scored
    def fetch(url):
        if url.endswith("b.jpg"): raise urllib.error.HTTPError(url, 404, "gone", {}, None)
        return jpeg(9) if url.endswith("c.jpg") else files[url]
    monkeypatch.setattr(commons, "_fetch", fetch); published.restore(); said = capsys.readouterr().out
    assert [i["id"] for i in read(theirs)] == ["a#0", "a#1", "c#0"]
    assert "https://commons/b" in said and "https://commons/c" in said and "https://commons/a" not in said
