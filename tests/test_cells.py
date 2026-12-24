import numpy as np
import pytest

from khatem import catalogue, cells, tiles

BLUE, WHITE, RED = (0, 0, .6), (1, 1, 1), (.8, 0, 0)


def squares(n, m, colour):
    return [(colour(i, j), [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]) for j in range(m) for i in range(n)]


def lengths(lat):
    return sorted(round(float(np.hypot(*v)), 2) for v in (lat["a"], lat["b"]))


def test_a_checkerboard_repeats_along_its_diagonals():
    lat = cells.find(squares(10, 10, lambda i, j: BLUE if (i + j) % 2 else WHITE))
    assert lat["kind"] == "repeats" and lengths(lat) == [1.41, 1.41] and abs(np.dot(lat["a"], lat["b"])) < .02


def test_a_one_colour_brick_wall_repeats():
    bricks = [(RED, [(2 * i + j % 2, j), (2 * i + j % 2 + 2, j), (2 * i + j % 2 + 2, j + 1), (2 * i + j % 2, j + 1)])
              for j in range(10) for i in range(6)]
    lat = cells.find(bricks)
    assert lat["kind"] == "repeats" and lengths(lat) == [1.41, 1.41]


def test_a_single_rosette_is_drawn_as_it_is():
    t = np.linspace(0, 2 * np.pi, 13)
    petals = [(BLUE if k % 2 else WHITE, [(0, 0), (np.cos(t[k]), np.sin(t[k])), (np.cos(t[k + 1]), np.sin(t[k + 1]))]) for k in range(12)]
    assert cells.find(petals)["kind"] == "drawn"


def test_a_band_is_a_border():
    lat = cells.find(squares(16, 1, lambda i, j: BLUE if i % 2 else WHITE))
    assert lat["kind"] == "border" and np.allclose(np.abs(lat["a"]), [2, 0], atol=.02) and lat["b"] is None


def test_layers_keep_the_drawing_order():
    big = [(BLUE, [(2 * i, 2 * j), (2 * i + 2, 2 * j), (2 * i + 2, 2 * j + 2), (2 * i, 2 * j + 2)]) for j in range(6) for i in range(6)]
    small = [(RED, [(2 * i + .5, 2 * j + .5), (2 * i + 1.5, 2 * j + .5), (2 * i + 1.5, 2 * j + 1.5), (2 * i + .5, 2 * j + 1.5)])
             for j in range(6) for i in range(6)]
    polys = big + small  # red painted over blue
    lat = cells.find(polys)
    assert lat["kind"] == "repeats" and cells.check(polys, lat["a"], lat["b"]) >= cells.CHECK
    order = [c for _, c, _ in cells.fill(cells.cell(polys, lat["a"], lat["b"]), lat["a"], lat["b"], (0, 0, 12, 12))]
    assert min(k for k, c in enumerate(order) if c == RED) > max(k for k, c in enumerate(order) if c == BLUE)


@pytest.mark.catalogue
def test_real_drawings():
    polys = tiles.read_pdf(catalogue.drawing("data211/BON21"))[0]
    lat = cells.find(polys)
    assert lat["kind"] == "repeats" and cells.check(polys, lat["a"], lat["b"]) >= cells.CHECK
    assert cells.find(tiles.read_pdf(catalogue.drawing("data0/RD1"))[0])["kind"] == "drawn"  # one large rosette
