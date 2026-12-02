"""PointingArrow: defaults, drawing and exclusion from 3D export."""

import math

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pytest

from floor_planner.elements import create_elements_registry
from floor_planner.elements.symbols.info import PointingArrow
from floor_planner.geometry_3d import is_3d_eligible
from floor_planner.variables import resolve_element_params


def test_registered():
    assert create_elements_registry()['pointing_arrow'] is PointingArrow


@pytest.mark.parametrize('length, expected', [(4.0, 0.5), (1.0, 0.25), (-1.0, 0.25)])
def test_default_descr_length(length, expected):
    arrow = PointingArrow(anchor_point=(0, 0), length=length, text='x')
    assert arrow.descr_length == pytest.approx(expected)


def test_explicit_descr_length():
    assert PointingArrow(anchor_point=(0, 0), length=4, text='x', descr_length=1.2).descr_length == 1.2


@pytest.mark.parametrize('line_angle, text_rotation', [(0, 0), (30, 30), (90, 90), (180, 0), (210, 30), (270, 90)])
def test_draw(line_angle, text_rotation):
    """Tip at the anchor point; description line from the break point; text centered on top of it, upright."""
    fig, ax = plt.subplots()
    PointingArrow(anchor_point=(1, 1), length=2, orientation_angle=45, description_line_angle=line_angle,
                  descr_length=1.0, text='meter').draw(ax)
    arrow, line, joint = ax.patches
    assert tuple(arrow.get_xy()[0]) == pytest.approx((1, 1))
    break_point = np.array([1, 1]) + 2 * np.array([math.cos(math.pi / 4), math.sin(math.pi / 4)])
    assert tuple(joint.center) == pytest.approx(tuple(break_point))
    a = math.radians(line_angle)
    line_end = break_point + np.array([math.cos(a), math.sin(a)])
    assert line.get_snap() is False  # else a thin horizontal/vertical line vanishes in the PNG
    corners = line.get_xy()[:4]
    assert (corners[0] + corners[3]) / 2 == pytest.approx(break_point)
    assert (corners[1] + corners[2]) / 2 == pytest.approx(line_end)
    (text,) = ax.texts
    assert text.get_text() == 'meter'
    assert text.get_rotation() % 360 == pytest.approx(text_rotation % 360)
    middle = (break_point + line_end) / 2
    t = math.radians(text_rotation)
    offset = np.array(text.get_position()) - middle
    assert offset @ np.array([math.cos(t), math.sin(t)]) == pytest.approx(0, abs=1e-9)   # centered
    assert offset @ np.array([-math.sin(t), math.cos(t)]) > 0                              # on top
    plt.close(fig)


def test_not_exported_to_3d():
    assert not is_3d_eligible(PointingArrow(anchor_point=(0, 0), length=1, text='x'))


def test_variables_resolved():
    """`text` takes {var} references; the description line parameters take expressions."""
    params = {'type': 'pointing_arrow', 'anchor_point': [0, 0], 'length': 'arrow_l', 'text': 'meter {meter_no}, {floor}',
              'descr_length': 'arrow_l / 2', 'description_line_angle': 'line_a + 90'}
    resolved = resolve_element_params(params, {'arrow_l': 2, 'meter_no': 'A-12', 'line_a': 90}, {'floor': 'parter'})
    assert resolved['text'] == 'meter A-12, parter'
    assert resolved['descr_length'] == pytest.approx(1)
    assert resolved['description_line_angle'] == pytest.approx(180)


def test_unknown_variable_in_text():
    with pytest.raises(ValueError, match="Unknown variable 'nope'"):
        resolve_element_params({'type': 'pointing_arrow', 'text': 'x {nope}'}, {})


@pytest.mark.parametrize('text, expected', [
    ('area {area:.2f} m2', 'area 12.35 m2'),
    ('{area:.1f}', '12.3'),
    ({'area:.0f': None}, '12'),                 # unquoted YAML: text: {area:.0f}
    ('{n:03d} / {name:>6}', '007 /   pump'),
    ('{area}', '12.3456'),
])
def test_text_format_spec(text, expected):
    """{var:spec} formats the variable with a Python format spec."""
    resolved = resolve_element_params({'text': text}, {'area': 12.3456, 'n': 7, 'name': 'pump'})
    assert resolved['text'] == expected


def test_text_format_spec_error():
    with pytest.raises(ValueError, match=r"Cannot format variable 'name' = 'pump' with '\.2f'"):
        resolve_element_params({'text': '{name:.2f}'}, {'name': 'pump'})
