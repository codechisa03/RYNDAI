import pytest
from backend.overlay.coordinates import map_model_point


def test_resize():
    assert map_model_point(400, 250, model_width=960, model_height=540,
                           crop_width=1920, crop_height=1080) == (800, 500)


@pytest.mark.parametrize("x,y", [(9, 10), (10, 9), (90, 50), (50, 90)])
def test_padding_is_not_a_target(x, y):
    with pytest.raises(ValueError):
        map_model_point(x, y, model_width=100, model_height=100,
                        crop_width=160, crop_height=160, pad_left=10, pad_top=10)


@pytest.mark.parametrize("scale", [1, 1.25, 1.5, 1.75, 2])
def test_signed_transform(scale):
    from backend.overlay.coordinates import CoordinateMapper
    mapper = CoordinateMapper((-1920, 100), (-1200, 50), scale)
    point = mapper.image(410, 270, size=(990, 590), crop=(10, 5, 1920, 1080),
                         capture=(20, 30), padding=(10, 20, 20, 30))
    assert point == (-1090, 635)
    assert mapper.from_dip(*mapper.to_dip(*point)) == point
    assert mapper.relative(10, 15, (-1100, 620, 20, 20)) == point
