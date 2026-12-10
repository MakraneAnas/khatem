import numpy as np, pytest
from khatem import baseline, catalogue, library, tiles

def mean_colour(X):  # a stand-in embedder, enough to test the plumbing
    v = X.reshape(len(X), -1, 3).mean(1).astype(np.float32) + 1
    return v / np.linalg.norm(v, axis=1, keepdims=True)

def test_six_views():
    assert baseline.views(np.zeros((448, 448, 3), np.uint8)).shape == (6, 224, 224, 3)

def test_scores_are_log_probabilities_per_crop():
    refs = mean_colour(np.random.default_rng(0).integers(0, 255, (4, 8, 8, 3), dtype=np.uint8))
    s = baseline.scores(np.zeros((300, 300, 3), np.uint8), refs, mean_colour)
    assert s.shape == (56, 4)
    np.testing.assert_allclose(np.exp(s).sum(1), 1, rtol=1e-5)

@pytest.mark.gpu
@pytest.mark.net
def test_a_clean_render_finds_its_own_drawing():
    ids = catalogue.mediterranean_ids()[:10]
    embed = baseline.dinov2()
    refs = baseline.references(ids, embed)
    img = library.render(tiles.read_pdf(catalogue.drawing(ids[1]))[0], 600)
    assert baseline.suggest(img, refs, embed, ids, k=1)[0][0] == ids[1]

def test_the_frame_suggester_loads_the_model_once_on_first_use():
    made = []
    def make_embed():
        made.append(1)
        return lambda X: np.tile(np.float32([[1, 0]]), (len(X), 1))   # every crop looks like the first pattern
    suggest = baseline.make_suggester(np.eye(2, dtype=np.float32), ["a/1", "a/2"], make_embed, k=2)
    assert made == []
    first = suggest(np.zeros((300, 300, 3), np.uint8)); suggest(np.zeros((300, 300, 3), np.uint8))
    assert made == [1] and [p for p, _ in first] == ["a/1", "a/2"]
