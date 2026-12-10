import io, json, threading, urllib.error, urllib.request
import numpy as np, pytest
from PIL import Image
from khatem.photos import label_server

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # never through a system proxy
GOOD = {"photo": "p1", "status": "no_pattern", "patterns": [], "material": "tile", "building": "Alhambra"}

FRAME = [[.55, .9], [.05, .1], [.5, .05], [.1, .95]]   # clicked in any order
SEEN = []                                              # the shapes the fake suggester was given

def fake_suggest(img):
    SEEN.append(img.shape)
    return [["data169/P165", 0.0]]

def start(photos, library):
    srv = label_server.make_server(0, photos, library, suggest=fake_suggest)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

@pytest.fixture
def server(tmp_path):
    photos, library = tmp_path / "photos", tmp_path / "library"
    (photos / "raw").mkdir(parents=True); (library / "thumbs").mkdir(parents=True)
    cands = [{"id": p, "title": f"File:{p}.jpg", "mime": "image/jpeg", "categories": ["Alhambra"]} for p in ("p1", "p2")]
    (photos / "candidates.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cands), encoding="utf-8")
    p1 = np.zeros((400, 600, 3), np.uint8); p1[:, :300] = (220, 30, 30); p1[:, 300:] = (30, 30, 220)
    Image.fromarray(p1).save(photos / "raw/p1.jpg")
    Image.fromarray(np.full((400, 600, 3), 128, np.uint8)).save(photos / "raw/p2.jpg")
    (photos / "suggestions.json").write_text(json.dumps({"p1": [["data5/J09A", -0.1]]}), encoding="utf-8")
    index = [{"id": i, "title": t, "symmetry": "p4m", "stars": [], "regions": r, "thumb": f"thumbs/{i.replace('/', '__')}.png"}
             for i, t, r in (("data5/J09A", "Bou Inania Madrasah, Fez", ["Morocco"]),
                             ("data169/P165", "Alhambra, Salon de Comares", ["Spain"]))]
    (library / "index.json").write_text(json.dumps(index), encoding="utf-8")
    srv = start(photos, library)
    yield srv
    srv.shutdown(); srv.server_close()

def url(server, path):
    return f"http://127.0.0.1:{server.server_address[1]}{path}"

def get(server, path):
    with OPENER.open(url(server, path)) as r:
        return json.loads(r.read().decode("utf-8"))

def post(server, body, expect=200):
    req = urllib.request.Request(url(server, "/api/label"), data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with OPENER.open(req) as r:
            return r.status == expect
    except urllib.error.HTTPError as e:
        return e.code == expect

def status(server, path):
    try:
        with OPENER.open(url(server, path)) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code

def test_labels_roundtrip_and_the_last_one_wins(server):
    post(server, {**GOOD, "status": "unsure"})
    post(server, {**GOOD, "status": "library", "patterns": ["data5/J09A"]})
    assert [(r["photo"], r["item"], r["corners"], r["status"]) for r in get(server, "/api/labels")] == [("p1", 0, None, "library")]
    assert [c["id"] for c in get(server, "/api/queue")] == ["p2"]

@pytest.mark.parametrize("bad", [{"status": "maybe"}, {"status": "library", "patterns": []},
                                 {"status": "library", "patterns": ["data0/NOPE"]}, {"building": ""}])
def test_bad_labels_are_refused(server, bad):
    assert post(server, {**GOOD, **bad}, expect=400)

def test_thumbnails_cannot_leave_their_folder(server):
    assert status(server, "/thumbs/..%2F..%2Fphotos%2Fcandidates.jsonl") == 404

def test_a_restarted_server_keeps_every_label(server, tmp_path):
    assert post(server, GOOD)
    again = start(tmp_path / "photos", tmp_path / "library")
    try:
        assert [(r["photo"], r["status"]) for r in get(again, "/api/labels")] == [("p1", "no_pattern")]
        assert [c["id"] for c in get(again, "/api/queue")] == ["p2"]
    finally:
        again.shutdown(); again.server_close()

def test_the_page_is_served_with_the_credit(server):
    with OPENER.open(url(server, "/")) as r:
        page = r.read().decode("utf-8")
    assert "<html" in page and "Tiling Database" in page and "/api/queue" in page

def test_each_frame_is_an_item_and_the_last_label_of_each_wins(server):
    post(server, {**GOOD, "item": 0, "corners": FRAME, "status": "library", "patterns": ["data5/J09A"]})
    post(server, {**GOOD, "item": 1, "corners": FRAME, "status": "not_in_library"})
    post(server, {**GOOD, "item": 0, "corners": FRAME, "status": "unsure"})
    got = {r["item"]: r for r in get(server, "/api/labels")}
    assert (got[0]["status"], got[1]["status"]) == ("unsure", "not_in_library")
    assert got[0]["corners"] == [[.05, .1], [.5, .05], [.55, .9], [.1, .95]]
    assert post(server, {**GOOD, "item": 2, "corners": None}, expect=400)          # only item 0 may be the whole photo

@pytest.mark.parametrize("corners", [[[.1, .1]] * 4, [[.1, .1], [.15, .1], [.15, .15], [.1, .15]], [[0, 0], [1, 0], [1, 1], [0, 2]]])
def test_unusable_frames_are_refused(server, corners):
    assert post(server, {**GOOD, "corners": corners}, expect=400)

def test_the_patch_is_cut_from_the_upright_photo(server, tmp_path):
    up = np.zeros((400, 600, 3), np.uint8); up[:, :300] = (220, 30, 30); up[:, 300:] = (30, 30, 220)
    exif = Image.Exif(); exif[0x0112] = 6                                          # "turn 90 degrees clockwise to show"
    Image.fromarray(np.ascontiguousarray(np.rot90(up))).save(tmp_path / "photos/raw/p3.jpg", exif=exif.tobytes())
    with open(tmp_path / "photos/candidates.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": "p3", "title": "File:p3.jpg", "mime": "image/jpeg"}) + "\n")
    with OPENER.open(url(server, "/api/patch/p3?c=0,0,.5,0,.5,1,0,1")) as r:
        img = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB")).astype(int)
    assert img.shape[:2] == (320, 240) and img[..., 0].mean() > 180 and img[..., 2].mean() < 80

def test_suggestions_follow_the_frame(server):
    SEEN.clear()
    req = urllib.request.Request(url(server, "/api/suggest"), data=json.dumps({"photo": "p1", "corners": FRAME}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with OPENER.open(req) as r:
        assert json.loads(r.read()) == [["data169/P165", 0.0]]
    assert len(SEEN) == 1 and SEEN[0][:2] == (341, 271)   # the frame's own height and width (sides 341 and 271 px)

def test_the_library_is_ordered_by_the_photos_place(server):
    assert get(server, "/api/place/p1")["tiers"] == {"data169/P165": 1}

def test_the_queue_starts_with_documented_buildings_taking_turns(server, tmp_path):
    more = {"p3": "Zellij in Morocco", "p4": "Bou Inania Madrasa, Fes", "p5": "Sala del Mexuar, Alhambra",
            "p6": "Prayer hall of the Bou Inania Madrasa, Fes", "p7": "Salon de Comares, Alhambra"}
    with open(tmp_path / "photos/candidates.jsonl", "a", encoding="utf-8") as f:
        for p, cat in more.items():
            f.write(json.dumps({"id": p, "title": f"File:{p}.jpg", "mime": "image/jpeg", "categories": [cat]}) + "\n")
            (tmp_path / "photos/raw" / f"{p}.jpg").write_bytes(b"\xff\xd8 the queue never opens it")
    assert [c["id"] for c in get(server, "/api/queue")] == ["p4", "p7", "p6", "p1", "p5", "p2", "p3"]

def test_a_buildings_library_items_are_counted_under_each_of_its_names(server, tmp_path):
    (tmp_path / "photos/sides.json").write_text(json.dumps({"same_as": {"Medersa Bou Inania": "Bou Inania Madrasa"}}), encoding="utf-8")
    assert all([post(server, {**GOOD, "item": 0, "corners": FRAME, "status": "library", "patterns": ["data5/J09A"], "building": "Bou-Inania  madrassa"}),
                post(server, {**GOOD, "item": 1, "corners": FRAME, "status": "library", "patterns": ["data5/J09A"], "building": "Medersa Bou Inania"}),
                post(server, {**GOOD, "item": 2, "corners": FRAME, "status": "not_in_library", "building": "Bou Inania Madrasa"}),
                post(server, {**GOOD, "item": 3, "corners": FRAME, "status": "skip", "building": "Bou Inania Madrasa"}),
                post(server, {**GOOD, "photo": "p2", "status": "no_pattern", "building": "Bou Inania Madrasa"})])
    assert get(server, "/api/building?name=bou%20inania%20madrasa") == {"items": 2}
