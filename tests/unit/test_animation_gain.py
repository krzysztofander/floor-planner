"""Unit tests: ``animation_gain`` of the door elements (Door3D.getAnimation)."""

import numpy as np
import pytest

from floor_planner.elements.foundation.door import Door
from floor_planner.elements.external.balcony_door import BalconyDoor
from floor_planner.elements.external.window_door import WindowDoorDouble
from floor_planner.elements.composite.comp_door_window import Composite_WindowDoorDouble
from floor_planner.elements.landscaping.glass_structures import (
    Composite_GlassDoor, SolidGlassDoor,
)

PARAMS = dict(anchor_point=(1.0, -1.0), doorway_width=1.0, door_width=0.9, thickness=0.12)


@pytest.mark.parametrize('door_type', ['hinged', 'sliding', 'garage'])
def test_default_gain_is_unchanged(door_type):
    assert Door(**PARAMS, door_type=door_type).animation == \
        Door(**PARAMS, door_type=door_type, animation_gain=1).animation


def test_hinged_rotation_scales():
    base = Door(**PARAMS).animation
    anim = Door(**PARAMS, animation_gain=0.5).animation
    assert anim['rotation'] == pytest.approx([r * 0.5 for r in base['rotation']])


def test_sliding_translation_scales():
    base = Door(**PARAMS, door_type='sliding').animation
    anim = Door(**PARAMS, door_type='sliding', animation_gain=3).animation
    assert anim['translation'] == pytest.approx([t * 3 for t in base['translation']])
    # pre/post (the closed pose) do not depend on the gain
    for key in ('pre_translation', 'post_translation', 'data'):
        assert anim[key] == base[key]


def test_garage_keeps_top_edge_fixed():
    h, g = 2.5, 1.05
    anim = Door(**PARAMS, door_type='garage', height=h, animation_gain=g).animation
    s = anim['scale'][1]
    assert s == pytest.approx(1 - 0.9 * g)
    assert anim['translation'][1] + s * h == pytest.approx(h)   # y of the top edge


def test_garage_gain_that_collapses_the_panel_raises():
    with pytest.raises(ValueError, match='animation_gain'):
        Door(**PARAMS, door_type='garage', animation_gain=1.2)


@pytest.mark.parametrize('cls', [SolidGlassDoor, BalconyDoor, WindowDoorDouble])
def test_door_classes_pass_the_gain(cls):
    base = cls(**PARAMS).animation
    anim = cls(**PARAMS, animation_gain=2).animation
    assert anim['rotation'] == pytest.approx([r * 2 for r in base['rotation']])


def test_composite_window_door_double_passes_the_gain_to_both_wings():
    base = Composite_WindowDoorDouble(**PARAMS).getList()
    wings = Composite_WindowDoorDouble(**PARAMS, animation_gain=2).getList()
    for b, w in zip(base, wings):
        assert w.animation['rotation'] == pytest.approx([r * 2 for r in b.animation['rotation']])


def test_composite_glass_door_frame_follows_the_gained_leaf():
    frame, leaf = Composite_GlassDoor(**PARAMS, door_type='sliding', animation_gain=3).getList()
    _, base_leaf = Composite_GlassDoor(**PARAMS, door_type='sliding').getList()
    assert leaf.animation['translation'] == \
        pytest.approx([t * 3 for t in base_leaf.animation['translation']])
    for key in ('translation', 'rotation', 'scale'):
        assert np.allclose(frame.animation[key], leaf.animation[key])


def test_animation_gain_accepts_variables():
    from floor_planner.variables import resolve_element_params
    params = resolve_element_params({'animation_gain': 'slide_k * 2'}, {'slide_k': 1.5})
    assert params['animation_gain'] == pytest.approx(3.0)
    params = resolve_element_params({'animation_gain': 'slide_k'}, {'slide_k': 1.5})
    assert params['animation_gain'] == pytest.approx(1.5)
