import gzip, json, re

import numpy as np, pytest
from khatem import catalogue, library, tiles

def test_render_shows_every_colour_of_the_drawing():
    polys = tiles.read_pdf(catalogue.drawing("data5/J09A"))[0]
    img = library.render(polys, 128)
    assert img.shape == (128, 128, 3) and img.dtype == np.uint8
    wanted = {tuple(int(round(v * 255)) for v in colour) for colour, _ in polys}
    assert wanted <= {tuple(int(v) for v in p) for p in np.unique(img.reshape(-1, 3), axis=0)}

@pytest.mark.parametrize("pid", ["data202/W2", "data111/G07A"])  # all white fills, and all black
def test_a_one_colour_drawing_still_shows_its_shapes(pid):
    img = library.render(tiles.read_pdf(catalogue.drawing(pid))[0], 128)
    assert img.reshape(-1, 3).std(0).max() > 10

def test_index_entries(tmp_path):
    a, b = library.build_index(["data169/P165", "data5/J09A"], tmp_path)
    assert a == {"id": "data169/P165", "title": "Bourgoin, Plate 165", "symmetry": "cmm", "stars": [14],
                 "regions": ["Syria"], "thumb": "thumbs/data169__P165.png"}
    assert b["symmetry"] == "p4m" and b["stars"] == [] and b["regions"] == ["Egypt", "Other shores"]
    assert (tmp_path / b["thumb"]).exists()


def test_a_repeating_pattern_file():
    p = library.pattern("data211/BON21")
    assert p["kind"] == "repeats" and abs(np.hypot(*p["cell"][0]) - 1) < 1e-3 and p["credit"] == library.CREDIT
    assert p["page"] == "https://tilingsearch.mit.edu/HTML/data211/BON21.html"
    assert all(re.fullmatch(r"#[0-9a-f]{6}", g) for g in p["groups"]) and {t["g"] for t in p["tiles"]} <= set(range(len(p["groups"])))

def test_a_pattern_that_does_not_repeat_keeps_its_drawing():
    p = library.pattern("data0/RD1")
    pts = np.concatenate([t["pts"] for t in p["tiles"]])
    assert p["kind"] == "drawn" and p["cell"] == [] and abs((pts.max(0) - pts.min(0)).max() - 1) < 1e-3

def test_a_pattern_with_no_record():
    assert library.pattern("data7/P54")["records"] == []

def test_the_site_data(tmp_path):
    counts = library.build_site(["data211/BON21", "data0/RD1"], tmp_path)
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert [e["id"] for e in index] == ["data211/BON21", "data0/RD1"] and counts["patterns"] == 2
    assert (tmp_path / "p/data211__BON21.json").exists() and (tmp_path / index[0]["thumb"]).exists()
    assert json.loads((tmp_path / "map.json").read_text(encoding="utf-8"))["land"]

def test_the_pack_holds_every_pattern_file(tmp_path):
    texts = {"data5__J09A": '{"id": "data5/J09A"}', "data8__PG155": '{"title": "Médersa"}'}; (tmp_path / "p").mkdir()
    for name, t in texts.items(): (tmp_path / f"p/{name}.json").write_text(t, encoding="utf-8")
    assert library.pack(tmp_path) == 2
    where, data = json.loads((tmp_path / "patterns.json").read_text(encoding="utf-8")), (tmp_path / "patterns.bin").read_bytes()
    assert {k: gzip.decompress(data[a:a + n]).decode("utf-8") for k, (a, n) in where.items()} == texts
