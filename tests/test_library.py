import gzip, json, re

import numpy as np, pytest
from khatem import catalogue, library, tiles

@pytest.mark.catalogue
def test_render_shows_every_colour_of_the_drawing():
    polys = tiles.read_pdf(catalogue.drawing("data5/J09A"))[0]
    img = library.render(polys, 128)
    assert img.shape == (128, 128, 3) and img.dtype == np.uint8
    wanted = {tuple(int(round(v * 255)) for v in colour) for colour, _ in polys}
    assert wanted <= {tuple(int(v) for v in p) for p in np.unique(img.reshape(-1, 3), axis=0)}

@pytest.mark.parametrize("pid", ["data202/W2", "data111/G07A"])  # all white fills, and all black
@pytest.mark.catalogue
def test_a_one_colour_drawing_still_shows_its_shapes(pid):
    img = library.render(tiles.read_pdf(catalogue.drawing(pid))[0], 128)
    assert img.reshape(-1, 3).std(0).max() > 10

@pytest.mark.catalogue
def test_index_entries(tmp_path):
    a, b = library.build_index(["data169/P165", "data5/J09A"], tmp_path)
    assert a == {"id": "data169/P165", "title": "Bourgoin, Plate 165", "symmetry": "cmm", "stars": [14],
                 "regions": ["Syria"], "thumb": "thumbs/data169__P165.png"}
    assert b["symmetry"] == "p4m" and b["stars"] == [] and b["regions"] == ["Egypt", "Other shores"]
    assert (tmp_path / b["thumb"]).exists()


@pytest.mark.catalogue
def test_a_repeating_pattern_file():
    p = library.pattern("data211/BON21")
    assert p["kind"] == "repeats" and abs(np.hypot(*p["cell"][0]) - 1) < 1e-3 and p["credit"] == library.CREDIT
    assert p["page"] == "https://tilingsearch.mit.edu/HTML/data211/BON21.html"
    assert all(re.fullmatch(r"#[0-9a-f]{6}", g) for g in p["groups"]) and {t["g"] for t in p["tiles"]} <= set(range(len(p["groups"])))

@pytest.mark.catalogue
def test_a_pattern_that_does_not_repeat_keeps_its_drawing():
    p = library.pattern("data0/RD1")
    pts = np.concatenate([t["pts"] for t in p["tiles"]])
    assert p["kind"] == "drawn" and p["cell"] == [] and abs((pts.max(0) - pts.min(0)).max() - 1) < 1e-3

def test_a_tile_drawn_twice_is_kept_once():
    square = [[0, 0], [.5, 0], [.5, .5], [0, .5]]; at = lambda dx, dy: [[x + dx, y + dy] for x, y in square]
    cell = [[1, 0], [0, 1]]
    first, other, again = ("#111111", square), ("#222222", at(.5, .5)), ("#333333", square[2:] + square[:2])
    assert library.once([first, other, again], cell) == [other, again]      # the later one is the one that shows
    assert library.once([first, ("#333333", at(1, 0))], cell) == [("#333333", at(1, 0))]    # the same one, a repeat further
    assert len(library.once([first, ("#333333", at(1, 0))], [])) == 2       # but not when the drawing doesn't repeat

def test_a_tile_that_crosses_itself_is_cut_there():
    bow = [[0, 0], [1, .501], [2, 0], [2, 1], [1, .499], [0, 1]]   # two halves whose tips overlap by a hair, as in data184/AL5
    eight = [[0, 0], [1, 1], [1, 0], [0, 1]]                       # two halves drawn in one go, as in data161/E525
    for tile, each in (bow, .5), (eight, .25):
        assert [round(tiles.area(p), 2) for p in library.apart(tile)] == [each, each]
    ring = [[0, 0], [2, 0], [2, 2], [0, 2], [0, 0], [.5, 1], [1, .5]]   # a hole that touches the edge at a corner, as in data204/DM1
    assert library.apart(ring) == [ring]


@pytest.mark.catalogue
def test_a_drawing_painted_over_itself_shows_the_last_coat():
    p = library.pattern("data166/P82TR")   # 1,096 shapes in the drawing, each one there twice
    assert len(p["tiles"]) == 548 and {t["g"] for t in p["tiles"]} == set(range(len(p["groups"])))

@pytest.mark.catalogue
def test_a_pattern_with_no_record():
    assert library.pattern("data7/P54")["records"] == []

@pytest.mark.catalogue
def test_the_site_data(tmp_path):
    counts = library.build_site(["data211/BON21", "data0/RD1"], tmp_path)
    index = json.loads((tmp_path / "index.json").read_text(encoding="utf-8"))
    assert [e["id"] for e in index] == ["data211/BON21", "data0/RD1"] and counts["patterns"] == 2
    assert (tmp_path / "p/data211__BON21.json").exists() and (tmp_path / index[0]["thumb"]).exists()
    assert json.loads((tmp_path / "map.json").read_text(encoding="utf-8"))["land"]
    credit = (tmp_path / "CREDIT.txt").read_text(encoding="utf-8")   # the thumbnails and the index have no room for it
    assert library.CREDIT in credit and "https://creativecommons.org/licenses/by-nc-sa/2.0/" in credit

def test_the_pack_holds_every_pattern_file(tmp_path):
    texts = {"data5__J09A": '{"id": "data5/J09A"}', "data8__PG155": '{"title": "Médersa"}'}; (tmp_path / "p").mkdir()
    for name, t in texts.items(): (tmp_path / f"p/{name}.json").write_text(t, encoding="utf-8")
    assert library.pack(tmp_path) == 2
    where, data = json.loads((tmp_path / "patterns.json").read_text(encoding="utf-8")), (tmp_path / "patterns.bin").read_bytes()
    assert {k: gzip.decompress(data[a:a + n]).decode("utf-8") for k, (a, n) in where.items()} == texts
