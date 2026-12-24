import json

import pytest
from khatem import paths, results


def test_the_interval_redraws_whole_buildings():
    assert results.by_building([True, False, True], ["a", "a", "a"]) == (None, None)        # one building alone says nothing of others
    assert results.by_building([True] * 4, ["a", "a", "b", "b"]) == (1, 1)
    lo, hi = results.by_building([True] * 10 + [False] * 10, [b for b in "abcd" for _ in range(5)])
    assert lo <= .25 and hi >= .75   # two buildings all right, two all wrong: 20 photos, but only four walls' worth of news


def test_two_models_are_compared_photo_by_photo():
    rows = lambda ranks: {"items": [{"id": str(i), "rank": r} for i, r in enumerate(ranks)]}
    where = {str(i): "abcde"[i // 4] for i in range(20)}
    a, b = rows([1] * 15 + [9] * 5), rows([1] * 10 + [9] * 5 + [3] + [9] * 4)
    assert results.compare(a, a, where, 5) == {"diff": 0, "lo": 0, "hi": 0, "only_a": 0, "only_b": 0}
    c = results.compare(a, b, where, 5)
    assert (c["diff"], c["only_a"], c["only_b"]) == (.2, 5, 1) and c["lo"] < .2 < c["hi"]


@pytest.fixture
def made_up(tmp_path, monkeypatch):
    """Four tile walls in two buildings and one of stone, scored by the app and by the baseline."""
    monkeypatch.setattr(paths, "RUNS", tmp_path / "runs"); monkeypatch.setattr(paths, "PHOTOS", tmp_path / "photos")
    monkeypatch.setattr(results, "_texts", lambda pid: {"data5/J09A": ["Alhambra, Sala de los Reyes", "Cairo, Egypt"]}[pid])
    item = lambda i, building, material="tile": {"id": f"{i}#0", "photo": str(i), "file": f"raw/{i}.jpg", "corners": None, "patterns": ["data5/J09A"], "building": building,
        "building_key": building.lower(), "material": material, "status": "library", "side": "test", "licence": "CC BY-SA 4.0", "artist": "Someone from Fez",
        "page": "https://commons.wikimedia.org/wiki/File:X.jpg"}
    items = [item(1, "Alhambra"), item(2, "Alhambra"), item(3, "Alhambra"), item(4, "Bahia"), item(5, "Bahia", "other")]
    (tmp_path / "photos").mkdir(); (tmp_path / "photos/photoset.json").write_text(json.dumps({"items": items}), encoding="utf-8")
    share = lambda hits, n: {"hits": hits, "n": n, "rate": hits / n, "lo": 0, "hi": 1}

    def put(name, ranks, side="test"):
        rows = [{"id": p["id"], "material": p["material"], "rank": r, "guesses": ["data0/RD1"]} for p, r in zip(items, ranks)]
        f = tmp_path / f"runs/eval/{name}-{side}.json"; f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"name": name, "at": "2026-12-24T12:00:00+00:00", "milestone": "final", "items": rows,
                                 "not_sure": {"threshold": .08, "library": share(1, 5), "other": share(4, 5)}}), encoding="utf-8")
    study = {"noise": {"n": 24, "diff": .007, "lo": -.06, "hi": .09}, "runs": [
        {"name": n, "off": off, "fake_top1": .9, "compare": {"n": 24, "diff": d, "lo": d - .1, "hi": d + .1, "five": 15}} for n, off, d in
        [("full", [], 0), ("full-seed1", [], .007), ("no-light", ["light"], -.01), ("no-blur", ["blur"], -.3)]]}
    (tmp_path / "runs/study").mkdir(parents=True); (tmp_path / "runs/study/study.json").write_text(json.dumps(study), encoding="utf-8")
    (tmp_path / "runs/phone").mkdir()
    report = lambda agent, gpu, ms: json.dumps({"agent": agent, "gpu": gpu, "photos": 55, "photo": ms, "slowest": 2 * ms})
    (tmp_path / "runs/phone/reports.jsonl").write_text("\n".join([report("Android Mobile", "arm valhall", 3000), report("Android Mobile", "arm valhall", 1834.3),
        json.dumps({"agent": "Android Mobile", "gpu": "arm valhall", "own": "2268 x 4032"}),
        report("Windows", "amd rdna-2", 400), report("Android Mobile", "amd rdna-2", 500)]) + "\n", encoding="utf-8")
    return put


def test_without_the_final_test_there_is_no_page(made_up):
    made_up("dinov2", [9, 9, 9, 9, 9]); made_up("long-3h", [1, 1, 9, 1, 1])
    with pytest.raises(ValueError, match="evaluate run --model phone --side test --milestone final"):
        results.numbers()


def test_the_numbers_count_tile_walls_only(made_up):
    made_up("phone", [1, 3, 700, 1, 1]); made_up("dinov2", [9, 1, 9, 30, 1]); made_up("long-3h", [1, 1, 9, 1, 1])
    n = results.numbers()
    assert (n["at"], n["n"], n["photos"], n["buildings"]) == ("2026-12-24", 4, 4, 2)
    khatem, baseline = n["scores"]
    assert [khatem[k]["hits"] for k in ("1", "5", "20")] == [2, 3, 3] and [baseline[k]["hits"] for k in ("1", "5", "20")] == [1, 1, 3]
    assert khatem["5"]["rate"] == .75 and khatem["5"]["lo"] <= .75 <= khatem["5"]["hi"]
    assert (n["gap"]["only_a"], n["gap"]["only_b"]) == (2, 0)
    assert n["earlier"] == {"at": "2026-12-24", "1": 3, "5": 3, "20": 4}   # the same network, on a computer
    assert n["where"] == [{"building": "Alhambra", "n": 3, "five": 2}, {"building": "Bahia", "n": 1, "five": 1}]
    assert n["recorded"] == {"there": {"n": 3, "five": 2}, "elsewhere": {"n": 1, "five": 1}}   # in the catalogue, in the very building of the photo
    assert n["not_sure"] == {"library": {"hits": 1, "n": 5}, "other": {"hits": 4, "n": 5}}
    assert [e["effect"] for e in n["effects"]] == ["blur", "light"] and n["effects"][0]["diff"] == -.3   # what costs most first
    assert n["speed"] == {"phone": results.PHONE, "photos": 55, "median": 1.8, "slowest": 3.7}


def test_a_photo_that_is_not_openly_licensed_is_refused(made_up):
    p = json.loads((paths.PHOTOS / "photoset.json").read_text(encoding="utf-8"))["items"][0]
    assert results.credit(p) == {"place": "Alhambra", "author": "Someone", "licence": "CC BY-SA 4.0",
                                 "licence_url": "https://creativecommons.org/licenses/by-sa/4.0/", "page": "https://commons.wikimedia.org/wiki/File:X.jpg"}
    with pytest.raises(ValueError, match="licence"):
        results.credit({**p, "licence": "All rights reserved"})


PUBLISHED = paths.ROOT / "site/public/results/results.json"

def test_every_published_picture_has_its_author_licence_and_page():
    r = json.loads(PUBLISHED.read_text(encoding="utf-8"))
    shown = [*r["pairs"], *r["misses"]]
    assert len(r["pairs"]) >= 3 and len(r["misses"]) == r["n"] - r["scores"][0]["5"]["hits"]   # every miss, not a choice of them
    for x in shown:
        assert (PUBLISHED.parent / x["photo"]).exists()
        c = x["credit"]
        assert c["place"] and c["author"] and c["licence"]
        assert c["licence_url"].startswith("https://creativecommons.org/") and c["page"].startswith("https://commons.wikimedia.org/")
    named = {x["photo"] for x in shown} | {f for x in r["pairs"] for f in x["fakes"]} | {"results.json", "CREDIT.txt"}
    assert {f.name for f in PUBLISHED.parent.iterdir()} == named
