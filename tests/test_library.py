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
