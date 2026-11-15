"""Unknown keys on groups, rooms and group templates abort with a message (Group._check_keys)."""

import pytest

from floor_planner import elements
from floor_planner.elements.foundation.group import Group
from floor_planner.elements.foundation.room import Room

REGISTRY = elements.create_elements_registry()


class _FloorPlan:
    def __init__(self):
        self.elements = []

    def add_element(self, element):
        self.elements.append(element)


def _create(cls, params, templates=None):
    Group.register_templates(templates or {})
    return cls.create_from_params(params, REGISTRY, _FloorPlan(), [], {}, {})


def _walls():
    return [{'type': 'wall', 'anchor_point': a, 'length': 4, 'thickness': 0.2, 'orientation_angle': angle,
             'room_edge': True} for a, angle in (([0, 0], 0), ([4, 0], 90), ([4, 4], 180), ([0, 4], 270))]


def test_group_with_every_known_key():
    group = _create(Group, {'type': 'group', 'label': 'g', 'id': 'G', 'anchor_point': [1, 1], 'color': 'red',
                            'vars': {'n': 2}, 'constants': {}, 'elements': [], 'embedded_dimensions': False,
                            'repeat_count': 'n', 'repeat_next': {'n': 'n'},
                            'macros': {}, 'force_macros': {}, 'include': [], 'macro': []})
    assert group.get_id() == 'G'


def test_room_with_every_known_key():
    room = _create(Room, {'type': 'room', 'label': 'r', 'id': 'R', 'purpose': 'living', 'anchor_point': [0, 0],
                          'color': 'red', 'vars': {}, 'elements': _walls(), 'embedded_dimensions': True})
    assert room.purpose == 'living'


@pytest.mark.parametrize('cls, params, error', [
    (Group, {'label': 'tymczasowy', 'force_macro': {'m': None}},
     r"group 'tymczasowy': unknown key\(s\) 'force_macro' \(did you mean 'force_macros'\?\); keys of a group: \["),
    (Group, {'id': 'G1', 'repeat_cont': 2, 'colour': 'red'},
     r"group 'G1': unknown key\(s\) 'repeat_cont' \(did you mean 'repeat_count'\?\), 'colour' \(did you mean 'color'\?\)"),
    (Group, {'xyz': 1}, r"group \(no label or id\): unknown key\(s\) 'xyz'; keys of a group"),
    (Group, {'label': 'g', 'layer': 'x'}, r"group 'g': unknown key\(s\) 'layer' \(a container has no layer.*force_macros"),
    (Group, {'label': 'g', 'purpose': 'living'}, r"group 'g': unknown key\(s\) 'purpose'"),
    (Room, {'label': 'r', 'elements': [], 'from_template': 't'}, r"room 'r': unknown key\(s\) 'from_template'"),
    (Room, {'label': 'r', 'elements': [], 'layer': 'x'}, r"room 'r': unknown key\(s\) 'layer'"),
    (Room, {'label': 'r', 'elements': [], 'purpouse': 'x'}, r"room 'r': .*'purpouse' \(did you mean 'purpose'\?\)"),
])
def test_unknown_keys_abort(cls, params, error):
    with pytest.raises(ValueError, match=error):
        _create(cls, params)


def test_room_repeat_keeps_its_own_message():
    with pytest.raises(ValueError, match='repeat_count not supported in a room'):
        _create(Room, {'label': 'r', 'elements': _walls(), 'repeat_count': 2})


def test_unknown_key_in_a_group_template_names_the_template():
    with pytest.raises(ValueError, match=r"group template 't': unknown key\(s\) 'colour' \(did you mean 'color'\?\)"):
        _create(Group, {'label': 'g', 'from_template': 't'}, templates={'t': {'elements': [], 'colour': 'red'}})


def test_unknown_key_checked_after_the_template_is_merged():
    group = _create(Group, {'label': 'g', 'from_template': 't'}, templates={'t': {'elements': [], 'color': 'red'}})
    assert group.color == 'red'


def test_nested_container_is_checked_too():
    with pytest.raises(ValueError, match=r"room 'inner': unknown key\(s\) 'macross' \(did you mean 'macros'\?\)"):
        _create(Group, {'label': 'outer', 'elements': [
            {'type': 'room', 'label': 'inner', 'macross': {}, 'elements': _walls()}]})
