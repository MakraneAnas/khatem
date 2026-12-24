import gzip, json
from pathlib import Path
import numpy as np, pytest, torch
from PIL import Image
from khatem import evaluate, net, paths, phone

def tiny():
    torch.manual_seed(0); return net.Net(7, pretrained=False).eval()

def test_a_frame_is_brought_to_800_px_before_it_is_straightened():
    img = phone.made(2000, 1500)
    assert phone.view(img, [[.1, .1], [.9, .1], [.9, .7], [.1, .7]]).shape[:2] == (450, 800)
    assert phone.view(img, None).shape[:2] == (600, 800)
    assert phone.view(img, [[.1, .1], [.3, .1], [.3, .3], [.1, .3]]).shape[:2] == (300, 400)   # small already: left alone

@pytest.fixture(scope="module")
def network(): return phone.to_onnx(tiny())

def test_the_8_bit_file_answers_like_the_network(network):
    x = torch.rand(3, 3, 160, 160)
    with torch.no_grad(): want = tiny()(x).numpy()
    got = phone.session(network).run(None, {"crops": x.numpy()})[0]
    assert len(network) < 12e6 and np.abs(got - want).max() < .1

def test_the_network_file_names_no_folder_of_this_computer(network):   # PyTorch notes where the code of each step is
    assert not any(x in network for x in (str(Path(net.__file__).parent).encode(), b"site-packages", b"pkg.torch"))

@pytest.fixture
def exported(tmp_path, monkeypatch):
    """Three made photos, two of them with a pattern, and a tiny untrained network exported for the phone."""
    for name in ("PHOTOS", "RUNS", "MODEL"): monkeypatch.setattr(paths, name, tmp_path / name.lower())
    (tmp_path / "photos/raw").mkdir(parents=True); (tmp_path / "runs/eval").mkdir(parents=True); items = []
    for i, status in enumerate(("library", "library", "no_pattern")):
        Image.fromarray(phone.made(900 + 100 * i, 700)).save(tmp_path / f"photos/raw/p{i}.png")
        items.append({"id": f"p{i}#0", "photo": f"p{i}", "item": 0, "corners": None if i else [[.2, .1], [.9, .2], [.8, .9], [.1, .8]],
                      "file": f"raw/p{i}.png", "status": status, "patterns": [f"a/{i}"] if i < 2 else [], "material": "tile", "building": f"b{i}",
                      "side": "validation", "licence": "CC BY-SA 4.0", "artist": "A. Person", "page": "https://commons.wikimedia.org/wiki/File:P.png"})
    (tmp_path / "photos/photoset.json").write_text(json.dumps({"items": items, "counts": {}}), encoding="utf-8")
    net.save(tiny(), [f"a/{i}" for i in range(7)], tmp_path / "runs/tiny/ident.pt")
    (tmp_path / "runs/eval/tiny-validation.json").write_text(json.dumps({"rule": ["sharp", 3]}), encoding="utf-8")
    return phone.export(tmp_path / "runs/tiny"), tmp_path

def test_the_export_holds_all_the_site_needs(exported):
    m, root = exported
    assert json.loads((root / "model/model.json").read_text(encoding="utf-8"), parse_constant=pytest.fail) == m   # no Infinity
    data = (root / "model" / m["file"]).read_bytes()
    assert len(data) == m["bytes"] and len(gzip.decompress(data)) > len(data)
    assert m["ids"] == [f"a/{i}" for i in range(7)] and m["rule"] == ["sharp", 3] and m["recipe"] == phone.RECIPE
    report = json.loads((root / "runs/eval/phone-validation.json").read_text(encoding="utf-8"))
    assert report["n"] == 2 and m["threshold"] == max(0, report["not_sure"]["threshold"])
    assert len(m["check"]["best"]) == len(m["check"]["logit"]) == 16 and "CC BY-NC-SA 2.0" in m["credit"]

def test_the_browser_gets_pythons_answers_to_compare_with(exported):
    m, root = exported
    items = json.loads((root / "runs/phone/check.json").read_text(encoding="utf-8"))["items"]
    assert [i["id"] for i in items] == ["p0#0", "p1#0", "p2#0", "turned"]
    assert items[0]["file"] == "photos/raw/p0.png" and items[-1]["file"] == "phone/turned.jpg"
    assert all(len(i["five"]) == 5 and i["sure"] == (i["score"] >= m["threshold"]) for i in items)
    assert [i["patterns"] for i in items] == [["a/0"], ["a/1"], [], ["a/0"]]
    with Image.open(root / "runs/phone/turned.jpg") as im: assert im.size == (700, 900) and im.getexif()[274] == 6

def test_a_rule_the_site_does_not_know_is_refused(exported):
    _, root = exported
    (root / "runs/eval/tiny-validation.json").write_text(json.dumps({"rule": ["max", 1]}), encoding="utf-8")
    with pytest.raises(ValueError, match="sharp"): phone.export(root / "runs/tiny")

def test_the_phone_is_always_scored_with_the_apps_own_rule(exported):   # or January's test could reuse another one
    m, _ = exported
    assert evaluate.run("phone", "validation")["rule"] == m["rule"]

def test_without_an_export_the_phone_says_what_to_run(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "MODEL", tmp_path / "nothing")
    with pytest.raises(ValueError, match="khatem.phone export"): phone.scorer()

def test_the_sites_fixture_is_what_python_answers_today():
    kept = json.loads((paths.ROOT / "site/src/phone.fixture.json").read_text(encoding="utf-8"))
    assert kept == json.loads(json.dumps(phone.fixture()))

def test_samples_keep_the_photo_and_its_credit(exported, monkeypatch):
    _, root = exported
    monkeypatch.setattr(paths, "SAMPLES", root / "samples"); monkeypatch.setattr(phone, "SAMPLES", {"p0#0": "a pillar"})
    phone.samples()
    s = json.loads((root / "samples/samples.json").read_text(encoding="utf-8"))[0]
    assert (root / "samples" / s["file"]).read_bytes() == (root / "photos/raw/p0.png").read_bytes()
    assert (s["author"], s["licence"], s["patterns"]) == ("A. Person", "CC BY-SA 4.0", ["a/0"]) and s["page"].startswith("https://commons")
    assert s["licence_url"] == "https://creativecommons.org/licenses/by-sa/4.0/" and s["place"] == "b0 (a pillar)"   # two photos may show one building
    with Image.open(root / "samples" / s["thumb"]) as im: assert min(im.size) == 320

def test_a_test_photo_is_never_a_sample(exported, monkeypatch):
    f = exported[1] / "photos/photoset.json"; f.write_text(f.read_text(encoding="utf-8").replace('"validation"', '"test"'), encoding="utf-8")
    monkeypatch.setattr(phone, "SAMPLES", {"p0#0": ""})
    with pytest.raises(ValueError, match="validation"): phone.samples(exported[1] / "samples")
    assert not (exported[1] / "samples").exists()

@pytest.mark.parametrize("name,page", [("CC BY 2.0", "licenses/by/2.0/"), ("CC BY-SA 3.0 es", "licenses/by-sa/3.0/es/"), ("CC0", "publicdomain/zero/1.0/")])
def test_a_licence_has_its_page(name, page):
    assert phone.licence_url(name) == "https://creativecommons.org/" + page

def test_a_licence_without_a_page_is_refused():   # a photo without its licence's link can't be shown
    with pytest.raises(ValueError, match="All rights"): phone.licence_url("All rights reserved")
