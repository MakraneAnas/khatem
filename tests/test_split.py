import json
from khatem.photos import split

def write_fixture(tmp_path):
    """Candidates q1 to q8 (q8 a duplicate of q1) and their labels, as test_finalize_rules describes."""
    cands = [{"id": f"q{i}", "title": f"File:q{i}.jpg", "mime": "image/jpeg", "licence": "CC BY-SA 4.0", "artist": "A",
              "page": f"https://commons.wikimedia.org/wiki/File:q{i}.jpg"} for i in range(1, 9)]
    cands[7]["duplicate_of"] = "q1"
    lab = lambda i, status, pats=(): {"photo": f"q{i}", "status": status, "patterns": list(pats), "material": "tile",
                                      "building": f"building {i}", "at": "2026-12-09T12:00:00+00:00"}
    labels = ([lab(1, "unsure")] + [lab(i, "library", ["data5/J09A"]) for i in (1, 2, 3, 4, 5, 8)]
              + [lab(6, "unsure"), lab(7, "library", ["data0/OUT"])])
    for name, rows in (("candidates.jsonl", cands), ("labels.jsonl", labels)):
        (tmp_path / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return tmp_path / "labels.jsonl", tmp_path / "candidates.jsonl"

def test_spellings_of_one_building_share_a_key():
    pairs = [("Mausoleum of Mohammed V", "Mausoleum of Mohamed V"), ("Madrasa Tashfiniya", "Madrassa Tashfiniya"),
             ("El Mechouar Palace", "El-Mechouar Palace"), ("Ben Youssef Madrasa", "Ben Yousef Madrasa"),
             ("Qarawiyyin Mosque", "Qarawiyin Mosque"), ("Médersa Bou Inania", "Medersa Bou Inania"),
             ("Bou Inania Madrasa, Fez", "  bou inania madrasa, fez ")]
    assert [a for a, b in pairs if split.building_key(a) != split.building_key(b)] == []

def test_finalize_rules(tmp_path):
    # Candidates q1 to q8; q8 has "duplicate_of": "q1".
    # Labels: q1 "unsure", then q1 to q5 and q8 "library" ["data5/J09A"]; q6 "unsure"; q7 "library" ["data0/OUT"].
    labels, candidates = write_fixture(tmp_path)
    got = split.finalize(labels, candidates, {"data5/J09A"}, tmp_path / "photoset.json")
    c = got["counts"]
    assert (c["capped"], c["unsure"], c["outside_1335"], c["duplicates"]) == (2, 1, 1, 1)
    kept = [p["id"] for p in got["items"] if p["status"] == "library"]
    assert kept == ["q1#0", "q2#0", "q3#0"]

def test_frames_are_items_and_one_building_gives_at_most_its_cap(tmp_path):
    C = [[.1, .1], [.9, .1], [.9, .9], [.1, .9]]
    cands = [{"id": q, "title": f"File:{q}.jpg", "mime": "image/jpeg"} for q in ("q1", "q2", "q3")]
    lab = lambda q, i, s, pats, b: {"photo": q, "item": i, "corners": C, "status": s, "patterns": pats, "material": "tile", "building": b}
    labels = [lab("q1", 0, "library", ["a/1"], "Dar Batha"), lab("q1", 1, "library", ["a/2"], "Dar Batha"),
              lab("q1", 2, "library", ["a/3"], "Dar Batha"),
              {"photo": "q2", "status": "library", "patterns": ["a/1"], "material": "tile", "building": "Bahia Palace"},  # an old label
              lab("q3", 0, "unsure", [], "Bahia Palace"), lab("q3", 1, "library", ["a/4"], "Bahia Palace"), lab("q3", 1, "skip", [], "Bahia Palace")]
    for name, rows in (("candidates.jsonl", cands), ("labels.jsonl", labels)):
        (tmp_path / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    got = split.finalize(tmp_path / "labels.jsonl", tmp_path / "candidates.jsonl", {"a/1", "a/2", "a/3", "a/4"},
                         tmp_path / "photoset.json", building_cap=2)
    assert [i["id"] for i in got["items"]] == ["q1#0", "q1#1", "q2#0"]
    assert (got["counts"]["building_capped"], got["counts"]["unsure"], got["counts"]["skipped"]) == (1, 1, 1)
    assert got["items"][0]["corners"] == C and got["items"][2]["corners"] is None

def write_labels(tmp_path, labels):
    cands = [{"id": q, "title": f"File:{q}.jpg", "mime": "image/jpeg"} for q in sorted({r["photo"] for r in labels})]
    for name, rows in (("candidates.jsonl", cands), ("labels.jsonl", labels)):
        (tmp_path / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return tmp_path / "labels.jsonl", tmp_path / "candidates.jsonl"

def test_library_items_fill_a_buildings_places_first(tmp_path):
    # q1 and q2 hold no pattern and come first by photo id; q3 is in the library. With room for two, q3 stays.
    lab = lambda q, s, pats: {"photo": q, "status": s, "patterns": pats, "material": "tile", "building": "Dar Batha"}
    labels, cands = write_labels(tmp_path, [lab("q1", "no_pattern", []), lab("q2", "no_pattern", []), lab("q3", "library", ["a/1"])])
    got = split.finalize(labels, cands, {"a/1"}, tmp_path / "photoset.json", building_cap=2)
    assert [i["id"] for i in got["items"]] == ["q1#0", "q3#0"] and got["counts"]["building_capped"] == 1

def sized_buildings():
    """Buildings b1 to b5 with 6, 5, 3, 2 and 1 library items, each its own pattern; c1 to c3 with 3, 2 and 1
    items holding no pattern."""
    rows = []
    for b, n, status in (("b1", 6, "library"), ("b2", 5, "library"), ("b3", 3, "library"), ("b4", 2, "library"),
                         ("b5", 1, "library"), ("c1", 3, "no_pattern"), ("c2", 2, "no_pattern"), ("c3", 1, "no_pattern")):
        rows += [{"photo": f"{b}p{j}", "status": status, "patterns": [f"a/{b}{j}"] if status == "library" else [],
                  "material": "tile", "building": b} for j in range(n)]
    return rows, {r["patterns"][0] for r in rows if r["patterns"]}

def test_validation_gets_about_a_third_of_the_library_items_then_of_the_rest(tmp_path):
    rows, ids = sized_buildings()
    labels, cands = write_labels(tmp_path, rows)
    got = split.finalize(labels, cands, ids, tmp_path / "photoset.json")
    sides = {i["building"]: i["side"] for i in got["items"]}
    assert sides == {"b1": "test", "b2": "validation", "b3": "test", "b4": "test", "b5": "validation",
                     "c1": "test", "c2": "validation", "c3": "test"}
    assert (got["counts"]["library_validation"], got["counts"]["library_test"]) == (6, 11)

def test_a_fixed_side_never_changes(tmp_path):
    rows, ids = sized_buildings()
    labels, cands = write_labels(tmp_path, rows)
    (tmp_path / "sides.json").write_text(json.dumps({"sides": {"b1": "validation"}}), encoding="utf-8")
    got = split.finalize(labels, cands, ids, tmp_path / "photoset.json", sides=tmp_path / "sides.json")
    sides = {i["building"]: i["side"] for i in got["items"]}
    assert (sides["b1"], sides["b2"]) == ("validation", "test")

def test_two_names_of_one_building_are_one_building(tmp_path):
    lab = lambda q, b: {"photo": q, "status": "library", "patterns": [f"a/{q}"], "material": "tile", "building": b}
    labels, cands = write_labels(tmp_path, [lab("q1", "Tomb of Moulay Ishmael, Meknes"), lab("q2", "Mausoleum of Moulay Ismail"),
                                            lab("q3", "Mausoleum of Moulay Ismail")])
    (tmp_path / "sides.json").write_text(json.dumps({"same_as": {"Mausoleum of Moulay Ismail": "Tomb of Moulay Ishmael, Meknes"}}),
                                         encoding="utf-8")
    got = split.finalize(labels, cands, {"a/q1", "a/q2", "a/q3"}, tmp_path / "photoset.json", building_cap=2,
                         sides=tmp_path / "sides.json")
    assert len(got["items"]) == 2 and got["counts"]["building_capped"] == 1
    assert {i["building_key"] for i in got["items"]} == {"tombofmoulayishmaelmeknes"} and len({i["side"] for i in got["items"]}) == 1
