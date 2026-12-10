import cv2, numpy as np, pytest
from khatem.photos import frame

def test_corners_in_any_order_come_back_clockwise_from_the_top_left():
    assert frame.order([[.8, .9], [.1, .1], [.9, .2], [.2, .8]]) == [[.1, .1], [.9, .2], [.8, .9], [.2, .8]]

@pytest.mark.parametrize("bad", [[[.1, .1]] * 3, [[.1, .1], [.9, .1], [.9, .9], [1.2, .9]], "four corners",
                                 [[.1, .1], [.9, .1], [.9, .9], [.1]]])
def test_anything_but_four_corners_inside_the_photo_is_refused(bad):
    with pytest.raises(ValueError, match="four corners"):
        frame.order(bad)

def test_a_small_or_flat_frame_is_refused_with_a_reason():
    assert frame.check([[.1, .1], [.2, .1], [.2, .2], [.1, .2]], 1000, 1000) == \
        "the frame is too small: its shortest side is 100 px, at least 160"
    assert "convex" in frame.check([[.1, .1], [.5, .1], [.9, .1], [.5, .1001]], 1000, 1000)
    assert frame.check([[.1, .1], [.9, .1], [.9, .9], [.1, .9]], 1000, 1000) is None

def test_straighten_undoes_a_perspective():
    yy, xx = np.indices((400, 400))
    board = np.dstack([((yy // 50 + xx // 50) % 2 * 255).astype(np.uint8)] * 3)
    seen = np.float32([[100, 80], [500, 60], [560, 450], [60, 420]])          # where the board's corners land
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [399, 0], [399, 399], [0, 399]]), seen)
    photo = cv2.warpPerspective(board, M, (600, 500))
    back = frame.straighten(photo, (seen / [600, 500]).tolist(), size=(400, 400))
    assert np.abs(back[25::50, 25::50, 0].astype(int) - board[25::50, 25::50, 0]).max() < 60

def test_a_frame_keeps_its_own_proportions():
    yy, xx = np.indices((500, 1000))
    board = np.dstack([((yy // 50 + xx // 50) % 2 * 255).astype(np.uint8)] * 3)
    back = frame.straighten(board, [[.1, .2], [.7, .2], [.7, .6], [.1, .6]])       # 600 x 200 px on the photo
    assert back.shape[:2] == (200, 600)
    assert np.abs(back[25::50, 25::50, 0].astype(int) - board[125:300:50, 125:700:50, 0]).max() < 60

def test_a_frame_too_big_or_too_small_is_scaled_whole():
    assert frame.shape([[0, 0], [1, 0], [1, 1], [0, 1]], 4000, 1000) == (1600, 400)
    assert frame.shape([[.1, .1], [.3, .1], [.3, .2], [.1, .2]], 1000, 1000) == (320, 160)
    assert frame.shape([[.1, .2], [.7, .2], [.7, .6], [.1, .6]], 1000, 500, longest=300) == (300, 100)

def test_no_frame_means_the_whole_photo():
    img = np.zeros((10, 20, 3), np.uint8)
    assert frame.patch(img, None) is img
