"""Unit tests: ``v_anchor`` / ``height`` defaults of walls, floors and ceilings from the options
(``default_options.<Type>`` / a floor plan's ``options.<Type>``)."""

import pytest
import yaml

from floor_planner.elements import Wall, WallND
from floor_planner.elements.foundation.surfaces import Ceiling, Floor
from floor_planner.options import get_vertical_default, set_element_options
from floor_planner.runner import run_project

WALL = dict(anchor_point=(0, 0), length=2.0, thickness=0.2)
SLAB = dict(anchor_point=(0, 0), size=(3.0, 2.0))


def _base(element):
    """v_anchor without the per-instance ordering offset."""
    return round(element.v_anchor, 3)


@pytest.fixture(autouse=True)
def _no_options():
    set_element_options({})
    yield
    set_element_options({})


# ── Element side ──────────────────────────────────────────────────────────────

def test_class_defaults_without_options():
    assert (_base(Wall(**WALL)), Wall(**WALL).height) == (0.01, 2.7)
    assert (_base(WallND(**WALL)), WallND(**WALL).height) == (0.01, 2.7)
    assert (_base(Floor(**SLAB)), Floor(**SLAB).height) == (0.0, 0.02)
    assert (_base(Ceiling(**SLAB)), Ceiling(**SLAB).height) == (2.69, 0.01)


def test_options_set_the_defaults():
    set_element_options({'Wall': {'v_anchor': 0.1, 'height': 2.5},
                         'Floor': {'v_anchor': 0.1, 'height': 0.05},
                         'Ceiling': {'v_anchor': 2.6, 'height': 0.3}})
    assert (_base(Wall(**WALL)), Wall(**WALL).height) == (0.1, 2.5)
    assert (_base(WallND(**WALL)), WallND(**WALL).height) == (0.1, 2.5)     # Wall covers WallND
    assert (_base(Floor(**SLAB)), Floor(**SLAB).height) == (0.1, 0.05)
    assert (_base(Ceiling(**SLAB)), Ceiling(**SLAB).height) == (2.6, 0.3)


def test_element_parameters_override_the_options():
    set_element_options({'Wall': {'v_anchor': 0.1, 'height': 2.5}, 'Ceiling': {'v_anchor': 2.6}})
    wall = Wall(**WALL, v_anchor=0.3, height=1.0)
    assert (_base(wall), wall.height) == (0.3, 1.0)
    ceiling = Ceiling(**SLAB, v_anchor=3.0)
    assert (_base(ceiling), ceiling.height) == (3.0, 0.01)
    # One option set, the other parameter given: each from its own source
    wall = Wall(**WALL, v_anchor=0.0)
    assert (_base(wall), wall.height) == (0.0, 2.5)


def test_one_option_leaves_the_other_default():
    set_element_options({'wall': {'HEIGHT': 3}})           # case-insensitive, like every option
    assert (_base(Wall(**WALL)), Wall(**WALL).height) == (0.01, 3.0)


def test_wallnd_option_overrides_the_wall_family():
    set_element_options({'Wall': {'height': 2.5}, 'WallND': {'height': 1.2}})
    assert Wall(**WALL).height == 2.5 and WallND(**WALL).height == 1.2


def test_other_options_do_not_fall_back_within_the_wall_family_for_display_keys():
    """The family only adds the fallback; an existing display option on Wall is still read as 'Wall'."""
    set_element_options({'Wall': {'label_color': 'blue'}})
    assert get_vertical_default('WallND', 'height', 2.7) == 2.7


@pytest.mark.parametrize('value', ['tall', True, None, [2.7]])
def test_non_numeric_option_is_an_error(value):
    set_element_options({'Wall': {'height': value}})
    if value is None:
        assert Wall(**WALL).height == 2.7                    # commented-out value: no option
        return
    with pytest.raises(ValueError, match="options.Wall.height: expected a number"):
        Wall(**WALL)


# ── Project side ──────────────────────────────────────────────────────────────

def _project(tmp_path, floor_plans, **settings):
    config = tmp_path / 'project.yml'
    config.write_text(yaml.safe_dump({
        'project': {'dpi': 50, 'pdf_file': None, 'png_dir': 'png', 'visualisation_dir': None},
        'default_layout': {'bottom_left_corner': [0, 0], 'top_right_corner': [6, 6],
                           'scale_numerator': 1, 'scale_denominator': 100},
        **settings,
        'floor_plans': floor_plans,
    }, sort_keys=False))
    return config


ROOM = {'type': 'room', 'anchor_point': [1, 1], 'label': 'r', 'elements': [
    {'type': 'wall', 'anchor_point': [0, 0], 'length': 3, 'thickness': 0.2, 'room_edge': True, 'label': 'south'},
    {'type': 'wallnd', 'anchor_point': [3, 0], 'length': 3, 'thickness': 0.2, 'orientation_angle': 90, 'room_edge': True},
    {'type': 'wall', 'anchor_point': [3, 3], 'length': 3, 'thickness': 0.2, 'orientation_angle': 180, 'room_edge': True},
    {'type': 'wall', 'anchor_point': [0, 3], 'length': 3, 'thickness': 0.2, 'orientation_angle': 270, 'room_edge': True,
     'height': 'wall_height + 1'},
    {'type': 'floor'},
    {'type': 'ceiling', 'v_anchor': 2.0},
]}


def _by_type(floor_plan):
    found = {}
    for element in floor_plan.elements:
        found.setdefault(type(element).__name__, []).append(element)
    return found


def test_project_defaults_floor_plan_override_and_element_override(tmp_path):
    config = _project(
        tmp_path,
        [{'title': {'text': 'Ground', 'font_size': 10}, 'elements': [ROOM]},
         {'title': {'text': 'Attic', 'font_size': 10}, 'elements': [ROOM],
          'options': {'Wall': {'height': 'wall_height - 0.5'}, 'Ceiling': {'v_anchor': 'wall_height - 0.51'}}}],
        vars={'wall_height': 2.8},
        default_options={'Wall': {'height': 'wall_height', 'v_anchor': 0.05, 'label_color': 'blue'},
                         'Floor': {'height': 0.1}, 'Ceiling': {'v_anchor': 'wall_height - 0.01', 'height': 0.2}},
    )
    ground, attic = run_project(config).project.floor_plans
    for floor_plan, wall_height, ceiling in ((ground, 2.8, 2.79), (attic, 2.3, 2.29)):
        found = _by_type(floor_plan)
        walls = found['Wall'] + found['WallND']
        assert sorted(w.height for w in walls) == [wall_height] * 3 + [3.8]        # one wall: its own height
        assert {_base(w) for w in walls} == {0.05}
        (floor,), (ceil,) = found['Floor'], found['Ceiling']
        assert (_base(floor), floor.height) == (0.0, 0.1)
        assert (_base(ceil), ceil.height) == (2.0, 0.2)                             # own v_anchor, option height
    # Ground floor's ceiling default when the element does not set it
    ground_default = _project(tmp_path, [{'title': {'text': 'G', 'font_size': 10}, 'elements': [
        {**ROOM, 'elements': ROOM['elements'][:-1] + [{'type': 'ceiling'}]}]}],
        default_options={'Ceiling': {'v_anchor': 2.79}})
    (fp,) = run_project(ground_default).project.floor_plans
    assert _base(_by_type(fp)['Ceiling'][0]) == 2.79


@pytest.mark.parametrize('where, settings', [
    ('default_options.Wall.height', {'default_options': {'Wall': {'height': 'no_such_var'}}}),
    (r'floor_plans\[0\].options.Ceiling.v_anchor', {'floor_plans_options': {'Ceiling': {'v_anchor': 'high'}}}),
])
def test_unresolvable_option_is_an_error(tmp_path, where, settings):
    plan = {'title': {'text': 'G', 'font_size': 10}, 'elements': [ROOM]}
    if 'floor_plans_options' in settings:
        plan['options'] = settings.pop('floor_plans_options')
    config = _project(tmp_path, [plan], vars={'wall_height': 2.8}, **settings)
    with pytest.raises(ValueError, match=f"{where}: expected a number"):
        run_project(config)
