"""Unit tests: door_type='garage' (floor_planner/elements/foundation/door.py)."""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pytest
from matplotlib.patches import Rectangle

from floor_planner.elements.foundation.door import (
    Door, Door2D, Door3D, GarageDoor2D, GarageDoor3D, SlidingDoor3D,
)

PARAMS = dict(anchor_point=(1.0, -1.0), doorway_width=5.0, door_width=5.0, thickness=0.3)


def _player_matrix(anim: dict, p: float) -> np.ndarray:
    """post × delta(p) × pre, as the 3D player builds it, with the delta scale
    interpolated from 1 towards ``scale`` (rotations are zero for this door)."""
    def trs(t, s):
        m = np.diag([*s, 1.0])
        m[:3, 3] = t
        return m
    pre = trs(anim['pre_translation'], anim['pre_scale'])
    post = trs(anim['post_translation'], anim['post_scale'])
    scale = 1 + (np.array(anim['scale']) - 1) * p
    delta = trs(np.array(anim['translation']) * p, scale)
    return post @ delta @ pre


def test_animation_shrinks_upwards():
    door = Door(**PARAMS, door_type='garage', height=2.5, opening_outside=True)
    anim = door.animation
    assert anim['rotation'] == [0, 0, 0]
    assert anim['translation'] == pytest.approx([0, 2.5 * 0.9, 0])
    assert anim['scale'] == pytest.approx([1, 0.1, 1])


@pytest.mark.parametrize('p', [0.0, 0.25, 0.5, 1.0])
def test_top_edge_stays_fixed_while_bottom_rises(p):
    height = 2.5
    door = Door(**PARAMS, door_type='garage', height=height)
    m = _player_matrix(door.animation, p)
    bottom = m @ np.array([0.0, 0.0, 0.0, 1.0])
    top = m @ np.array([0.0, height, 0.0, 1.0])
    assert top[1] == pytest.approx(height)
    assert bottom[1] == pytest.approx(p * height * 0.9)


def test_panel_placed_in_wall_like_sliding_door():
    kwargs = dict(doorway_width=5.0, door_width=5.0, thickness=0.3,
                  opening_outside=True, hinges_depth=0.05)
    garage, sliding = GarageDoor3D(**kwargs), SlidingDoor3D(**kwargs)
    garage.calcNormalisationAndOffset()
    sliding.calcNormalisationAndOffset()
    assert garage.getPreAnimationTRS() == sliding.getPreAnimationTRS()
    assert garage.getPostAnimationTRS() == sliding.getPostAnimationTRS()


def test_default_height_and_external_model_height():
    assert Door(**PARAMS, door_type='garage').animation['translation'][1] == pytest.approx(2.1 * 0.9)
    anim = Door3D(doorway_width=2.0, door_width=1.8, thickness=0.2, door_type='garage').getAnimation()
    assert anim['translation'] == pytest.approx([0, 2.1 * 0.9, 0])


def test_other_door_types_keep_unit_scale():
    for door_type in ('hinged', 'sliding'):
        assert Door(**PARAMS, door_type=door_type).animation['scale'] == [1, 1, 1]


def test_invalid_folded_scale():
    with pytest.raises(ValueError):
        GarageDoor3D(doorway_width=1, door_width=1, thickness=0.2, folded_scale=0)


def test_unknown_door_type():
    with pytest.raises(ValueError, match='garage'):
        Door(**PARAMS, door_type='rolling')


def test_2d_is_a_hollow_rectangle_like_a_window():
    door2d = Door2D(anchor_point=(0, 0), doorway_width=1.2, door_width=1.0,
                    thickness=0.3, door_type='garage')
    assert isinstance(door2d.door2D, GarageDoor2D)
    fig, ax = plt.subplots()
    door2d.draw2D('black', 1, ax)
    rects = [p for p in ax.patches if isinstance(p, Rectangle)]
    # two frame bars + white gap + two wall-face lines; no dashed panel, no arrow
    assert len(rects) == 5
    assert not ax.texts
    lines = [r for r in rects if r.get_width() == pytest.approx(1.0)
             and r.get_height() == pytest.approx(0.03)]
    assert sorted(r.get_xy()[1] for r in lines) == pytest.approx([0.0, 0.27])
    plt.close(fig)
