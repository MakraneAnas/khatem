import json, cv2, numpy as np, pytest
from pathlib import Path
from khatem.photos import commons

FIXTURE = Path(__file__).parent / "fixtures/commons_imageinfo.json"

@pytest.mark.parametrize("name,ok", [("CC BY-SA 4.0", True), ("CC BY 2.0", True), ("CC0", True),
    ("Public domain", True), ("CC BY-NC-SA 2.0", False), ("CC BY-ND 3.0", False), ("Fair use", False), ("", False)])
def test_only_free_licences(name, ok):
    assert commons.free_licence(name) is ok

def test_parse_keeps_author_licence_and_page():
    infos = commons.parse_infos(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert len(infos) == 3
    for i in infos:
        assert i["licence"] and i["artist"] and "<" not in i["artist"] and len(i["id"]) == 12
        assert i["page"].startswith("https://commons.wikimedia.org/wiki/File:")

def test_collecting_twice_adds_nothing_new(tmp_path, monkeypatch):
    info = lambda t: {"id": t[-6:], "title": t, "page": "p", "url": "u", "width": 800, "height": 600,
                      "mime": "image/jpeg", "licence": "CC BY-SA 4.0", "artist": "A", "categories": []}
    monkeypatch.setattr(commons, "members", lambda c, d: ["File:A.jpg", "File:A.jpg", "File:B.jpg"])
    monkeypatch.setattr(commons, "infos", lambda titles: [info(t) for t in titles])
    assert commons.collect(["X"], 1, tmp_path) == 2
    assert commons.collect(["X"], 1, tmp_path) == 0

def test_a_resized_copy_is_a_near_duplicate():
    y, x = np.mgrid[0:300, 0:400]
    img = np.dstack([x * 255 // 400, y * 255 // 300, (x + y) * 255 // 700]).astype(np.uint8)
    img[100:200, 150:250] = 255
    small = cv2.resize(img, (200, 150), interpolation=cv2.INTER_AREA)
    flipped = np.ascontiguousarray(img[:, ::-1])  # left-right: rows of this picture read the same upside down
    assert bin(commons.dhash(img) ^ commons.dhash(small)).count("1") <= 6
    assert bin(commons.dhash(img) ^ commons.dhash(flipped)).count("1") > 6

@pytest.mark.net
def test_the_zellij_category_lists_files():
    assert len(commons.members("Zellij", 0)) > 0

def test_david_wades_photos_never_enter(tmp_path, monkeypatch):
    info = lambda t, artist: {"id": t[-6:], "title": t, "page": "p", "url": "u", "width": 800, "height": 600,
                              "mime": "image/jpeg", "licence": "CC BY-SA 4.0", "artist": artist, "categories": []}
    monkeypatch.setattr(commons, "members", lambda c, d: ["File:A.jpg", "File:B.jpg"])
    monkeypatch.setattr(commons, "infos", lambda titles: [info("File:A.jpg", "David Wade"), info("File:B.jpg", "B")])
    assert commons.collect(["X"], 1, tmp_path) == 1
    assert "File:A.jpg" not in (tmp_path / "candidates.jsonl").read_text(encoding="utf-8")

def test_download_marks_near_duplicates_and_unusable_files(tmp_path, monkeypatch):
    y, x = np.mgrid[0:300, 0:400]
    img = np.dstack([x * 255 // 400, y * 255 // 300, (x + y) * 255 // 700]).astype(np.uint8)
    png = lambda a: cv2.imencode(".png", np.ascontiguousarray(a[:, :, ::-1]))[1].tobytes()
    files = {"u1": png(img), "u2": png(cv2.resize(img, (320, 240), interpolation=cv2.INTER_AREA)),
             "u3": png(img[:, ::-1]), "u4": b"not an image"}
    rows = [{"id": f"q{i}", "title": f"File:{i}.png", "url": f"u{i}", "mime": "image/png"} for i in range(1, 5)]
    (tmp_path / "candidates.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    monkeypatch.setattr(commons, "_fetch", lambda url: files[url])
    assert commons.download(tmp_path) == 4
    got = {r["id"]: r for r in map(json.loads, (tmp_path / "candidates.jsonl").read_text(encoding="utf-8").splitlines())}
    assert got["q2"]["duplicate_of"] == "q1" and "duplicate_of" not in got["q1"] and "duplicate_of" not in got["q3"]
    assert "unusable" in got["q4"] and "unusable" not in got["q1"] and (tmp_path / "raw/q1.png").exists()
    assert commons.download(tmp_path) == 0

def test_marking_fetches_nothing_and_finds_near_duplicates_on_disk(tmp_path, monkeypatch):
    y, x = np.mgrid[0:300, 0:400]
    img = np.dstack([x * 255 // 400, y * 255 // 300, (x + y) * 255 // 700]).astype(np.uint8)
    png = lambda a: cv2.imencode(".png", np.ascontiguousarray(a[:, :, ::-1]))[1].tobytes()
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw/q1.png").write_bytes(png(img))
    (tmp_path / "raw/q2.png").write_bytes(png(cv2.resize(img, (320, 240), interpolation=cv2.INTER_AREA)))
    rows = [{"id": f"q{i}", "title": f"File:{i}.png", "url": f"u{i}", "mime": "image/png"} for i in range(1, 4)]
    (tmp_path / "candidates.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    monkeypatch.setattr(commons, "_fetch", lambda url: pytest.fail(f"fetched {url}"))
    commons.mark(tmp_path)
    got = {r["id"]: r for r in map(json.loads, (tmp_path / "candidates.jsonl").read_text(encoding="utf-8").splitlines())}
    assert got["q2"]["duplicate_of"] == "q1" and got["q3"]["unusable"] == "not downloaded" and "unusable" not in got["q1"]

def test_being_asked_to_slow_down_stops_without_blaming_the_photo(tmp_path, monkeypatch):
    import urllib.error
    rows = [{"id": "q1", "title": "File:1.jpg", "url": "u1", "mime": "image/jpeg"}]
    (tmp_path / "candidates.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    def busy(url):
        raise urllib.error.HTTPError(url, 429, "Too Many Requests", {"Retry-After": "600"}, None)
    monkeypatch.setattr(commons, "_fetch", busy)
    with pytest.raises(urllib.error.HTTPError):
        commons.download(tmp_path)
    assert "unusable" not in (tmp_path / "candidates.jsonl").read_text(encoding="utf-8")
    assert commons.FILE_GAP >= 5

def test_the_crawl_skips_print_and_art_categories(monkeypatch):
    tree = {"Category:Zellij in Fez": [(14, "Category:Zellij in Dar Batha"), (14, "Category:Zellij of Morocco in art"), (6, "File:A.jpg")],
            "Category:Zellij in Dar Batha": [(6, "File:B.jpg")], "Category:Zellij of Morocco in art": [(6, "File:C.jpg")]}
    monkeypatch.setattr(commons, "_get", lambda p: {"query": {"categorymembers": [{"ns": n, "title": t} for n, t in tree[p["cmtitle"]]]}})
    assert commons.members("Zellij in Fez", 1) == ["File:A.jpg", "File:B.jpg"]

def test_prints_and_paintings_are_marked_and_never_fetched(tmp_path, monkeypatch):
    img = lambda seed: cv2.imencode(".png", np.random.default_rng(seed).integers(0, 255, (300, 300, 3), dtype=np.uint8))[1].tobytes()
    rows = [{"id": "q1", "title": "File:Zellij.jpg", "url": "u1", "mime": "image/png", "categories": ["Zellij in Fez"]},
            {"id": "q2", "title": "File:Owen Jones - Grammar of Ornament - 1868 - plate 043.jpg", "url": "u2", "mime": "image/png"},
            {"id": "q3", "title": "File:The Palace Guard.jpg", "url": "u3", "mime": "image/png", "categories": ["Zellij of Morocco in art"]},
            {"id": "q4", "title": "File:Fez 1900.jpg", "url": "u4", "mime": "image/png", "categories": ["19th-century oil paintings"]},
            {"id": "q5", "title": "File:Zellij in Saidia hotel.jpg", "url": "u5", "mime": "image/png", "categories": ["Blue, green, white in art"]}]
    (tmp_path / "candidates.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    (tmp_path / "raw").mkdir(); (tmp_path / "raw/q4.png").write_bytes(img(4))         # downloaded before this rule
    fetched = []
    monkeypatch.setattr(commons, "_fetch", lambda url: fetched.append(url) or img(int(url[1:])))
    commons.download(tmp_path)
    got = {r["id"]: r for r in map(json.loads, (tmp_path / "candidates.jsonl").read_text(encoding="utf-8").splitlines())}
    assert fetched == ["u1", "u5"] and "unusable" not in got["q1"] and "unusable" not in got["q5"]
    assert {got[q]["unusable"] for q in ("q2", "q3", "q4")} == {"not a photo: a print, drawing or painting"}
