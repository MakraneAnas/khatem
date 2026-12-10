import json
import numpy as np, pytest
from PIL import Image
from khatem import catalogue, evaluate, library, paths, tiles

def test_max_rule_takes_each_patterns_best_crop():
    lp = np.log(np.array([[.7, .2, .1], [.1, .1, .8]]))
    assert evaluate.vote(lp, ("max", 1)).argmax() == 2

def test_rank_takes_the_best_of_several_true_patterns():
    assert evaluate.rank(np.array([.1, .5, .3, .9]), [2, 1]) == 2

def test_ties_do_not_count_against_us():
    assert evaluate.rank(np.array([.5, .5]), [1]) == 1

def test_topk_rates_and_interval():
    t = evaluate.topk([1] * 60 + [3] * 20 + [30] * 20)
    assert t["1"]["rate"] == .6 and t["5"]["rate"] == .8 and t["20"]["rate"] == .8
    assert t["1"]["lo"] < .6 < t["1"]["hi"]

def test_choose_rule_prefers_a_rule_that_ranks_the_truth_first():
    lp = np.log(np.array([[.05, .95], [.7, .3], [.7, .3], [.7, .3]]))  # "mean" ranks the truth second
    rule = evaluate.choose_rule({"a": lp}, {"a": [1]})
    assert evaluate.rank(evaluate.vote(lp, rule), [1]) == 1

def test_test_photos_need_a_milestone():
    with pytest.raises(ValueError, match="milestones"):
        evaluate.run("research/model/ident.pt", "test")

@pytest.mark.gpu
def test_a_validation_run_then_a_milestone_run(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "PHOTOS", tmp_path / "photos"); monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    (tmp_path / "photos/raw").mkdir(parents=True)
    ids = catalogue.mediterranean_ids()[:3]
    photos = []
    for i, (pid, side) in enumerate(zip(ids, ("validation", "validation", "test"))):
        Image.fromarray(library.render(tiles.read_pdf(catalogue.drawing(pid))[0], 480)).save(tmp_path / f"photos/raw/r{i}.png")
        photos.append({"id": f"r{i}#0", "photo": f"r{i}", "item": 0, "corners": None, "file": f"raw/r{i}.png",
                       "status": "library", "patterns": [pid], "material": "tile" if i else "other", "building": f"b{i}",
                       "side": side})
    (tmp_path / "photos/photoset.json").write_text(json.dumps({"items": photos, "counts": {}}), encoding="utf-8")
    val = evaluate.run("research/model/ident.pt", "validation", name="t")
    assert val["n"] == 2 and tuple(val["rule"]) in evaluate.RULES
    assert val["tile"]["1"]["n"] == 1 and val["other"]["1"]["n"] == 1
    assert all(p["rank"] >= 1 and len(p["guesses"]) == 5 for p in val["items"])
    test = evaluate.run("research/model/ident.pt", "test", milestone="check", name="t")
    assert test["n"] == 1 and test["rule"] == val["rule"]
    assert (tmp_path / "runs/eval/t-test.json").exists()
    assert len((tmp_path / "runs/eval/test_log.jsonl").read_text(encoding="utf-8").splitlines()) == 1

def test_a_framed_item_is_scored_on_its_straightened_patch(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "PHOTOS", tmp_path / "photos"); monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    (tmp_path / "photos/raw").mkdir(parents=True)
    Image.fromarray(np.zeros((400, 600, 3), np.uint8)).save(tmp_path / "photos/raw/p1.png")
    item = {"id": "p1#0", "photo": "p1", "item": 0, "corners": [[.1, .1], [.6, .1], [.6, .9], [.1, .9]], "file": "raw/p1.png",
            "status": "library", "patterns": ["a/2"], "material": "tile", "building": "B", "side": "validation"}
    (tmp_path / "photos/photoset.json").write_text(json.dumps({"items": [item], "counts": {}}), encoding="utf-8")
    seen = []
    def fake(img):
        seen.append(img.shape)
        return np.log(np.tile([[.2, .8]], (3, 1)))
    monkeypatch.setattr(evaluate, "network_scorer", lambda path, device="cuda": (fake, ["a/1", "a/2"]))
    rep = evaluate.run("runs/x/ident.pt", "validation")
    assert seen[0][:2] == (320, 300) and rep["items"][0]["id"] == "p1#0" and rep["items"][0]["rank"] == 1

def whole(pid, building, side):
    return {"id": f"{pid}#0", "photo": pid, "item": 0, "corners": None, "file": f"raw/{pid}.png", "status": "library",
            "patterns": ["a/2"], "material": "tile", "building": building, "side": side}

def scored_photoset(tmp_path, monkeypatch, items):
    """Black photos for the items, and a fake network that always ranks a/2 first."""
    monkeypatch.setattr(paths, "PHOTOS", tmp_path / "photos"); monkeypatch.setattr(paths, "RUNS", tmp_path / "runs")
    (tmp_path / "photos/raw").mkdir(parents=True)
    for p in items:
        Image.fromarray(np.zeros((400, 600, 3), np.uint8)).save(tmp_path / "photos" / p["file"])
    (tmp_path / "photos/photoset.json").write_text(json.dumps({"items": items, "counts": {}}), encoding="utf-8")
    fake = lambda img: np.log(np.tile([[.2, .8]], (3, 1)))
    monkeypatch.setattr(evaluate, "network_scorer", lambda path, device="cuda": (fake, ["a/1", "a/2"]))

def test_the_first_score_fixes_every_buildings_side(tmp_path, monkeypatch):
    scored_photoset(tmp_path, monkeypatch, [whole("p1", "Dar Batha", "validation"), whole("p2", "Bahia Palace", "test")])
    evaluate.run("runs/x/ident.pt", "validation")
    fixed = json.loads((tmp_path / "photos/sides.json").read_text(encoding="utf-8"))["sides"]
    assert fixed == {"darbatha": "validation", "bahiapalace": "test"}

def test_a_photo_set_that_moves_a_fixed_building_is_refused(tmp_path, monkeypatch):
    scored_photoset(tmp_path, monkeypatch, [whole("p1", "Dar Batha", "validation")])
    (tmp_path / "photos/sides.json").write_text(json.dumps({"sides": {"darbatha": "test"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="split again"):
        evaluate.run("runs/x/ident.pt", "validation")
