"""Includes and macros: elements (`type: <file>.yml`), variables (`vars` lists), parameters (`include`), macros."""

import pytest
import yaml

from floor_planner.elements.foundation.group import Group
from floor_planner.elements.foundation.room import Room
from floor_planner.elements.foundation.surfaces import Floor
from floor_planner.elements.symbols.info import DimensionArrow
from floor_planner.includes import YamlLoader, is_include
from floor_planner.runner import run_project


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(content, sort_keys=False))
    return path


def _arrow(label, x=0, y=0, **extra):
    return {'type': 'dimension_arrow', 'anchor_point': [x, y], 'length': 1, 'label': label, **extra}


def _labels(content):
    return [entry.get('label') for entry in content]


# ── Loader ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('entry, expected', [
    ({'type': 'a.yml'}, True), ({'type': 'dir/a.YAML'}, True), ({'type': 'wall'}, False),
    ({'type': 'a.yml.bak'}, False), ({'label': 'a.yml'}, False), ('a.yml', False),
])
def test_is_include(entry, expected):
    assert is_include(entry) is expected


def test_include_is_spliced_in_place(tmp_path):
    _write(tmp_path / 'part.yml', [_arrow('b'), _arrow('c')])
    main = _write(tmp_path / 'main.yml', [_arrow('a'), {'type': 'part.yml'}, _arrow('d')])
    assert _labels(YamlLoader().load(main)) == ['a', 'b', 'c', 'd']


def test_includes_in_nested_lists(tmp_path):
    _write(tmp_path / 'part.yml', [_arrow('x')])
    main = _write(tmp_path / 'main.yml', {'floor_plans': [{'elements': [
        {'type': 'group', 'elements': [{'type': 'room', 'elements': [{'type': 'part.yml'}]}]}]}]})
    content = YamlLoader().load(main)
    room = content['floor_plans'][0]['elements'][0]['elements'][0]
    assert _labels(room['elements']) == ['x']


def test_paths_relative_to_the_including_file(tmp_path):
    _write(tmp_path / 'common' / 'dims.yml', [_arrow('dims')])
    _write(tmp_path / 'rooms' / 'kitchen' / 'kitchen.yml', [_arrow('kitchen'), {'type': '../../common/dims.yml'}])
    _write(tmp_path / 'rooms' / 'all.yml', [{'type': 'kitchen/kitchen.yml'}])
    main = _write(tmp_path / 'main.yml', [{'type': 'rooms/all.yml'}])
    loader = YamlLoader()
    assert _labels(loader.load(main)) == ['kitchen', 'dims']
    assert loader.included_files == [(tmp_path / p).resolve() for p in
                                     ('rooms/all.yml', 'rooms/kitchen/kitchen.yml', 'common/dims.yml')]


def test_absolute_path(tmp_path):
    part = _write(tmp_path / 'elsewhere' / 'part.yml', [_arrow('abs')])
    main = _write(tmp_path / 'project' / 'main.yml', [{'type': str(part)}])
    assert _labels(YamlLoader().load(main)) == ['abs']


def test_same_file_included_many_times(tmp_path):
    _write(tmp_path / 'shared.yml', [_arrow('shared')])
    _write(tmp_path / 'a.yml', [{'type': 'shared.yml'}])
    _write(tmp_path / 'b.yml', [{'type': 'shared.yml'}, {'type': 'shared.yml'}])
    main = _write(tmp_path / 'main.yml', [{'type': 'a.yml'}, {'type': 'b.yml'}])
    content = YamlLoader().load(main)
    assert _labels(content) == ['shared'] * 3
    # Independent copies
    content[0]['label'] = 'changed'
    assert _labels(content) == ['changed', 'shared', 'shared']


@pytest.mark.parametrize('files', [
    {'main.yml': [{'type': 'main.yml'}]},
    {'main.yml': [{'type': 'a.yml'}], 'a.yml': [{'type': 'sub/b.yml'}], 'sub/b.yml': [{'type': '../a.yml'}]},
])
def test_circular_include(tmp_path, files):
    for name, content in files.items():
        _write(tmp_path / name, content)
    with pytest.raises(ValueError, match='circular include'):
        YamlLoader().load(tmp_path / 'main.yml')


def test_circular_include_names_the_chain(tmp_path):
    _write(tmp_path / 'a.yml', [{'type': 'b.yml'}])
    _write(tmp_path / 'b.yml', [{'type': 'a.yml'}])
    main = _write(tmp_path / 'main.yml', [{'type': 'a.yml'}])
    with pytest.raises(ValueError) as error:
        YamlLoader().load(main)
    assert f"{tmp_path / 'a.yml'} -> {tmp_path / 'b.yml'} -> {tmp_path / 'a.yml'}" in str(error.value)


def test_include_takes_no_other_keys(tmp_path):
    _write(tmp_path / 'part.yml', [_arrow('x')])
    main = _write(tmp_path / 'main.yml', [{'type': 'part.yml', 'vars': {'a': 1}}])
    with pytest.raises(ValueError, match='put the include in a group'):
        YamlLoader().load(main)


def test_missing_file(tmp_path):
    main = _write(tmp_path / 'main.yml', [{'type': 'nope.yml'}])
    with pytest.raises(FileNotFoundError, match='nope.yml'):
        YamlLoader().load(main)


def test_mapping_format_and_templates(tmp_path):
    _write(tmp_path / 'part.yml', {'group_templates': {'t': {'elements': [_arrow('in_template')]}},
                                   'elements': [_arrow('x')]})
    main = _write(tmp_path / 'main.yml', [{'type': 'part.yml'}])
    loader = YamlLoader()
    assert _labels(loader.load(main)) == ['x']
    assert loader.group_templates == {'t': {'elements': [_arrow('in_template')]}}


def test_empty_file(tmp_path):
    (tmp_path / 'empty.yml').write_text('')
    main = _write(tmp_path / 'main.yml', [_arrow('a'), {'type': 'empty.yml'}])
    assert _labels(YamlLoader().load(main)) == ['a']


@pytest.mark.parametrize('content', [{'vars': {}, 'elements': []}, {'elements': {'a': 1}}, 'text'])
def test_invalid_included_content(tmp_path, content):
    _write(tmp_path / 'part.yml', content)
    main = _write(tmp_path / 'main.yml', [{'type': 'part.yml'}])
    with pytest.raises(ValueError, match='included file holds a list'):
        YamlLoader().load(main)


# ── Project run ───────────────────────────────────────────────────────────────

def _run(tmp_path, floor_plan, **config):
    main = _write(tmp_path / 'project.yml', {
        'project': {'dpi': 50},
        'default_layout': {'bottom_left_corner': [0, 0], 'top_right_corner': [20, 20],
                           'scale_numerator': 1, 'scale_denominator': 100},
        **config,
        'floor_plans': [floor_plan],
    })
    return run_project(main).project.floor_plans[0].elements


def _arrows(created):
    return {e.label: tuple(e.anchor_point) for e in created if isinstance(e, DimensionArrow)}


def test_included_elements_use_the_vars_where_they_land(tmp_path):
    _write(tmp_path / 'parts' / 'marker.yml', [_arrow('{name}', 'x', 'y')])
    created = _run(tmp_path, {'elements': [
        {'type': 'group', 'label': 'g1', 'vars': {'x': 1, 'y': 2, 'name': 'first'}, 'anchor_point': [10, 0],
         'elements': [{'type': 'parts/marker.yml'}]},
        {'type': 'group', 'label': 'g2', 'vars': {'x': 'top_x * 2', 'y': 0, 'name': 'second'},
         'elements': [{'type': 'parts/marker.yml'}]},
    ]}, vars={'top_x': 3})
    assert _arrows(created) == {'first': (11, 2), 'second': (6, 0)}


def test_include_in_room_and_repeated_group(tmp_path):
    wall = {'type': 'wall', 'length': 4, 'thickness': 0.2, 'room_edge': True}
    _write(tmp_path / 'walls.yml', [
        {**wall, 'anchor_point': [0, 0], 'orientation_angle': 0},
        {**wall, 'anchor_point': [4, 0], 'orientation_angle': 90},
        {**wall, 'anchor_point': [4, 4], 'orientation_angle': 180},
        {**wall, 'anchor_point': [0, 4], 'orientation_angle': 270},
        {'type': 'floor', 'label': 'parquet'},
    ])
    _write(tmp_path / 'room.yml', [{'type': 'room', 'label': 'r', 'elements': [{'type': 'walls.yml'}]}])
    created = _run(tmp_path, {'elements': [
        {'type': 'group', 'vars': {'x': 0}, 'repeat_count': 2, 'repeat_next': {'x': 'x + 5'},
         'anchor_point': ['x', 0], 'elements': [{'type': 'room.yml'}]},
    ]})
    rooms = [e for e in created if isinstance(e, Room)]
    assert [r.label for r in rooms] == ['r_i1', 'r_i2']
    assert [r.anchor_point for r in rooms] == [(0, 0), (5, 0)]
    assert sorted(e.label for e in created if isinstance(e, Floor)) == ['parquet_i1', 'parquet_i2']


def test_templates_and_reusable_files_with_includes(tmp_path):
    _write(tmp_path / 'lib' / 'templates.yml', {'group_templates': {'marked': {
        'vars': {'x': 0}, 'elements': [_arrow('from_template', 'x', 0)]}}})
    _write(tmp_path / 'lib' / 'part.yml', [_arrow('from_reusable', 2, 0)])
    _write(tmp_path / 'lib' / 'reusable.yml', [{'type': 'part.yml'}])
    created = _run(tmp_path, {
        'inherited_elements': ['lib_set'],
        'elements': [{'type': 'lib/templates.yml'},
                     {'type': 'group', 'from_template': 'marked', 'vars': {'x': 7}}],
    }, reusable_elements={'lib_set': 'lib/reusable.yml'})
    assert _arrows(created) == {'from_reusable': (2, 0), 'from_template': (7, 0)}
    assert any(isinstance(e, Group) for e in created)


def test_textures_searched_next_to_included_files(tmp_path):
    _write(tmp_path / 'lib' / 'deep' / 'part.yml', [_arrow('x')])
    main = _write(tmp_path / 'project.yml', {
        'project': {'dpi': 50},
        'default_layout': {'bottom_left_corner': [0, 0], 'top_right_corner': [5, 5],
                           'scale_numerator': 1, 'scale_denominator': 100},
        'floor_plans': [{'elements': [{'type': 'lib/deep/part.yml'}]}],
    })
    yaml_dirs = run_project(main).project.yaml_dirs
    assert yaml_dirs == [tmp_path.resolve(), (tmp_path / 'lib' / 'deep').resolve()]


# ── Variable includes ─────────────────────────────────────────────────────────

def test_vars_list_merges_in_order_later_wins(tmp_path):
    _write(tmp_path / 'common.yml', {'a': 1, 'b': 'a * 2', 'c': 3})
    main = _write(tmp_path / 'main.yml', {'vars': ['common.yml', {'a': 5, 'd': 'c + 1'}]})
    merged = YamlLoader().load(main)['vars']
    # Overridden `a` keeps its position, before `b` computed from it
    assert list(merged.items()) == [('a', 5), ('b', 'a * 2'), ('c', 3), ('d', 'c + 1')]


def test_vars_single_file_shorthand_and_vars_section(tmp_path):
    _write(tmp_path / 'common.yml', {'vars': {'a': 1}})
    main = _write(tmp_path / 'main.yml', {'vars': 'common.yml'})
    assert YamlLoader().load(main)['vars'] == {'a': 1}


def test_vars_files_nest_relative_to_their_folder(tmp_path):
    _write(tmp_path / 'lib' / 'base.yml', {'a': 1, 'b': 2})
    _write(tmp_path / 'lib' / 'house.yml', ['base.yml', {'b': 20, 'c': 30}])
    main = _write(tmp_path / 'main.yml', {'vars': ['lib/house.yml']})
    loader = YamlLoader()
    assert loader.load(main)['vars'] == {'a': 1, 'b': 20, 'c': 30}
    assert loader.included_files == [(tmp_path / p).resolve() for p in ('lib/house.yml', 'lib/base.yml')]


def test_vars_in_groups_rooms_templates_and_included_files(tmp_path):
    _write(tmp_path / 'parts' / 'v.yml', {'x': 1})
    _write(tmp_path / 'parts' / 'group.yml', [{'type': 'group', 'vars': ['v.yml', {'y': 2}], 'elements': []}])
    main = _write(tmp_path / 'main.yml', {
        'group_templates': {'t': {'vars': 'parts/v.yml', 'elements': []}},
        'floor_plans': [{'elements': [
            {'type': 'room', 'vars': ['parts/v.yml'], 'elements': []},
            {'type': 'parts/group.yml'}]}]})
    content = YamlLoader().load(main)
    assert content['group_templates']['t']['vars'] == {'x': 1}
    room, group = content['floor_plans'][0]['elements']
    assert room['vars'] == {'x': 1} and group['vars'] == {'x': 1, 'y': 2}


def test_vars_file_redefinition_warns_parent_override_is_silent(tmp_path, capsys):
    _write(tmp_path / 'a.yml', {'x': 1, 'y': 1})
    _write(tmp_path / 'b.yml', {'y': 2})
    main = _write(tmp_path / 'main.yml', {'vars': ['a.yml', {'x': 5}, 'b.yml']})
    assert YamlLoader().load(main)['vars'] == {'x': 5, 'y': 2}
    out = capsys.readouterr().out
    assert out.count('WARNING') == 1 and "redefines ['y']" in out


@pytest.mark.parametrize('files, error', [
    ({'main.yml': {'vars': ['main.yml']}}, 'circular include'),
    ({'main.yml': {'vars': ['a.yml']}, 'a.yml': ['main.yml']}, 'circular include'),
    ({'main.yml': {'vars': ['missing.yml']}}, 'file not found'),
    ({'main.yml': {'vars': [3]}}, 'vars list holds'),
    ({'main.yml': {'vars': ['a.yml']}, 'a.yml': 'text'}, 'holds a mapping of variables'),
])
def test_vars_errors(tmp_path, files, error):
    for name, content in files.items():
        _write(tmp_path / name, content)
    with pytest.raises((ValueError, FileNotFoundError), match=error):
        YamlLoader().load(tmp_path / 'main.yml')


def test_vars_mapping_unchanged(tmp_path):
    main = _write(tmp_path / 'main.yml', {'vars': {'a': 'b.yml'}, 'x': {'vars': {'p': [1, 2]}}})
    assert YamlLoader().load(main) == {'vars': {'a': 'b.yml'}, 'x': {'vars': {'p': [1, 2]}}}


def test_project_with_included_vars(tmp_path):
    _write(tmp_path / 'common' / 'sizes.yml', {'step': 2, 'offset': 1})
    _write(tmp_path / 'common' / 'local.yml', {'x': 'offset + step'})
    created = _run(tmp_path, {'elements': [
        _arrow('global', 'offset', 0),
        {'type': 'group', 'vars': ['common/local.yml', {'y': 3}],
         'elements': [_arrow('in_group', 'x', 'y')]},
    ]}, vars=['common/sizes.yml', {'offset': 4}])
    assert _arrows(created) == {'global': (4, 0), 'in_group': (6, 3)}


# ── Parameter includes ────────────────────────────────────────────────────────

def test_params_are_defaults_own_keys_win(tmp_path):
    _write(tmp_path / 'style.yml', {'length': 2, 'color': 'red', 'label': 'from_file'})
    main = _write(tmp_path / 'main.yml', [_arrow('a', include='style.yml')])
    assert YamlLoader().load(main) == [{**_arrow('a'), 'color': 'red'}]
    assert list(YamlLoader().load(main)[0])[0] == 'type'        # own keys keep their order


def test_params_nested_mappings_merge_lists_replace(tmp_path):
    _write(tmp_path / 'style.yml', {
        'textures': {'top': {'texture': 't.jpg'}, 'underside': {'texture': 'u.jpg', 'diffuse': [1, 1, 1]}},
        'size': [1, 2]})
    main = _write(tmp_path / 'main.yml', [{'type': 'gable_roof', 'include': 'style.yml', 'size': [3, 4],
                                           'textures': {'underside': {'diffuse': [2, 2, 2]}}}])
    assert YamlLoader().load(main) == [{'type': 'gable_roof', 'size': [3, 4], 'textures': {
        'underside': {'texture': 'u.jpg', 'diffuse': [2, 2, 2]}, 'top': {'texture': 't.jpg'}}}]


def test_params_list_later_file_wins_and_nesting_relative(tmp_path):
    _write(tmp_path / 'lib' / 'base.yml', {'color': 'red', 'length': 1, 'label': 'base'})
    _write(tmp_path / 'lib' / 'style.yml', {'include': 'base.yml', 'color': 'blue'})
    _write(tmp_path / 'other.yml', {'length': 5})
    main = _write(tmp_path / 'main.yml', {'type': 'group', 'include': ['lib/style.yml', 'other.yml']})
    assert YamlLoader().load(main) == {'type': 'group', 'color': 'blue', 'length': 5, 'label': 'base'}


def test_params_vars_merge_file_first(tmp_path):
    _write(tmp_path / 'sizes.yml', {'a': 1, 'b': 2})
    _write(tmp_path / 'lib' / 'style.yml', {'vars': ['../sizes.yml', {'c': 'a + b'}]})
    main = _write(tmp_path / 'main.yml', {'include': 'lib/style.yml', 'vars': {'b': 5}})
    assert YamlLoader().load(main) == {'vars': {'a': 1, 'b': 5, 'c': 'a + b'}}


def test_params_file_can_bring_type_and_elements(tmp_path):
    _write(tmp_path / 'parts.yml', [_arrow('p')])
    _write(tmp_path / 'boxed.yml', {'type': 'group', 'elements': [{'type': 'parts.yml'}]})
    main = _write(tmp_path / 'main.yml', [{'include': 'boxed.yml', 'label': 'g'}])
    assert YamlLoader().load(main) == [{'label': 'g', 'type': 'group', 'elements': [_arrow('p')]}]


@pytest.mark.parametrize('files, error', [
    ({'main.yml': {'include': 'main.yml'}}, 'circular include'),
    ({'main.yml': [{'include': 'a.yml'}], 'a.yml': {'include': 'main.yml'}}, 'circular include'),
    ({'main.yml': {'include': 'missing.yml'}}, 'file not found'),
    ({'main.yml': {'include': {'a': 1}}}, 'takes a parameter file'),
    ({'main.yml': {'include': 'a.yml'}, 'a.yml': [1, 2]}, 'holds a mapping of parameters'),
])
def test_params_errors(tmp_path, files, error):
    for name, content in files.items():
        _write(tmp_path / name, content)
    with pytest.raises((ValueError, FileNotFoundError), match=error):
        YamlLoader().load(tmp_path / 'main.yml')


def test_project_with_included_params(tmp_path):
    _write(tmp_path / 'common' / 'arrow.yml', {'length': 'len', 'anchor_point': [0, 'y']})
    created = _run(tmp_path, {'elements': [
        {'type': 'group', 'vars': {'len': 3, 'y': 2}, 'elements': [
            {'type': 'dimension_arrow', 'label': 'a', 'include': 'common/arrow.yml'},
            {'type': 'dimension_arrow', 'label': 'b', 'include': 'common/arrow.yml', 'anchor_point': [4, 1]},
        ]},
    ]})
    arrows = {e.label: e for e in created if isinstance(e, DimensionArrow)}
    assert tuple(arrows['a'].anchor_point) == (0, 2) and tuple(arrows['b'].anchor_point) == (4, 1)
    assert arrows['a'].length == 3


# ── Macros ────────────────────────────────────────────────────────────────────

def _group(elements, macros=None, **extra):
    group = {'type': 'group', **extra, 'elements': elements}
    if macros is not None:
        group['macros'] = macros
    return group


def _load(tmp_path, content, name='main.yml'):
    return YamlLoader().load(_write(tmp_path / name, content))


def test_macro_parameters_are_defaults_own_keys_win(tmp_path):
    loaded = _load(tmp_path, [_group(
        [{'type': 'gable_roof', 'macro': 'roof', 'height': 5, 'label': 'W',
          'textures': {'underside': {'diffuse': [2, 2, 2]}}}],
        macros={'roof': {'height': 3, 'v_anchor': 'wall_h', 'textures': {
            'underside': {'texture': 'u.jpg', 'diffuse': [1, 1, 1]}}}})])
    assert loaded == [{'type': 'group', 'elements': [{
        'type': 'gable_roof', 'height': 5, 'label': 'W',
        'textures': {'underside': {'texture': 'u.jpg', 'diffuse': [2, 2, 2]}}, 'v_anchor': 'wall_h'}]}]


def test_macro_list_later_wins_and_macro_uses_macros(tmp_path):
    loaded = _load(tmp_path, [_group(
        [{'type': 'x', 'macro': ['a', 'b']}, {'type': 'y', 'macro': 'c'}],
        macros={'a': {'p': 1, 'q': 1}, 'b': {'q': 2}, 'c': {'macro': ['a', 'b'], 'r': 3}})])
    assert loaded[0]['elements'] == [{'type': 'x', 'p': 1, 'q': 2}, {'type': 'y', 'r': 3, 'p': 1, 'q': 2}]


def test_macro_scope_children_and_override(tmp_path):
    loaded = _load(tmp_path, [_group([
        {'type': 'x', 'macro': 'm'},
        _group([{'type': 'y', 'macro': ['m', 'n']},
                {'type': 'room', 'label': 'r', 'macros': {'m': {'v': 'room'}},
                 'elements': [{'type': 'z', 'macro': 'm'}]}],
               macros={'m': {'v': 'inner'}}),
        {'type': 'w', 'macro': 'm'},
    ], macros={'m': {'v': 'outer'}, 'n': {'n': 1}})])
    outer = loaded[0]['elements']
    assert outer[0] == {'type': 'x', 'v': 'outer'} and outer[2] == {'type': 'w', 'v': 'outer'}
    inner = outer[1]['elements']
    assert inner[0] == {'type': 'y', 'v': 'inner', 'n': 1}
    assert inner[1] == {'type': 'room', 'label': 'r', 'elements': [{'type': 'z', 'v': 'room'}]}


def test_container_uses_its_own_macros_and_outer_ones_in_definitions(tmp_path):
    loaded = _load(tmp_path, [_group([
        _group([], macros={'m': {'macro': 'm', 'extra': 1}, 'pos': {'anchor_point': [1, 2]}}, macro='pos'),
    ], macros={'m': {'base': 0}})])
    assert loaded[0]['elements'][0] == {'type': 'group', 'elements': [], 'anchor_point': [1, 2]}


def test_macro_redefinition_used_by_later_macros(tmp_path):
    """Like vars: an overridden macro keeps its position, macros after it use the new one."""
    _write(tmp_path / 'common.yml', {'roof': {'height': 3}, 'flat': {'macro': 'roof', 'inner_height': 0}})
    loaded = _load(tmp_path, [_group([{'type': 'x', 'macro': 'flat'}],
                                     macros=['common.yml', {'roof': {'height': 5}}])])
    assert loaded[0]['elements'] == [{'type': 'x', 'height': 5, 'inner_height': 0}]


def test_macro_files_forms_and_relative_includes(tmp_path):
    _write(tmp_path / 'lib' / 'style.yml', {'color': 'red'})
    _write(tmp_path / 'lib' / 'a.yml', {'macros': {'a': {'include': 'style.yml', 'p': 1}}})
    _write(tmp_path / 'lib' / 'all.yml', ['a.yml', {'b': {'q': 2}}])
    loaded = _load(tmp_path, [_group([{'type': 'x', 'macro': ['a', 'b']}], macros='lib/all.yml')])
    assert loaded[0]['elements'] == [{'type': 'x', 'color': 'red', 'p': 1, 'q': 2}]


def test_include_then_macro_then_own(tmp_path):
    _write(tmp_path / 'p.yml', {'a': 'file', 'b': 'file', 'c': 'file'})
    loaded = _load(tmp_path, [_group([{'type': 'x', 'c': 'own', 'macro': 'm', 'include': 'p.yml'}],
                                     macros={'m': {'b': 'macro', 'c': 'macro'}})])
    assert loaded[0]['elements'] == [{'type': 'x', 'c': 'own', 'a': 'file', 'b': 'macro'}]


def test_included_files_use_macros_where_they_land(tmp_path):
    _write(tmp_path / 'parts.yml', [{'type': 'x', 'macro': 'm'}])
    _write(tmp_path / 'params.yml', {'macro': 'm', 'k': 1})
    loaded = _load(tmp_path, [_group([{'type': 'parts.yml'}, {'type': 'y', 'include': 'params.yml'}],
                                     macros={'m': {'v': 1}})])
    assert loaded[0]['elements'] == [{'type': 'x', 'v': 1}, {'type': 'y', 'v': 1, 'k': 1}]


def test_template_macros_own_only(tmp_path):
    _write(tmp_path / 'templates.yml', {'group_templates': {'t': {'elements': [{'type': 'x', 'macro': 'm'}]}}})
    loaded = _load(tmp_path, {
        'group_templates': {'t': {'macros': {'m': {'v': 't'}}, 'elements': [{'type': 'x', 'macro': 'm'}]}},
        'floor_plans': [{'elements': [_group([], macros={'m': {'v': 'g'}}, from_template='t')]}]})
    assert loaded['group_templates'] == {'t': {'elements': [{'type': 'x', 'v': 't'}]}}
    # A template does not see the macros of a group around its definition or use
    with pytest.raises(ValueError, match="unknown macro 'm'"):
        _load(tmp_path, [_group([{'type': 'templates.yml'}], macros={'m': {}})])



def test_macro_file_redefinition_warns(tmp_path, capsys):
    _write(tmp_path / 'a.yml', {'m': {'v': 1}})
    _write(tmp_path / 'b.yml', {'m': {'v': 2}})
    loaded = _load(tmp_path, [_group([{'type': 'x', 'macro': 'm'}], macros=['a.yml', 'b.yml', {'m': {'v': 3}}])])
    assert loaded[0]['elements'] == [{'type': 'x', 'v': 3}]
    out = capsys.readouterr().out
    assert out.count('WARNING') == 1 and 'b.yml' in out and "['m']" in out


@pytest.mark.parametrize('content, error', [
    ([_group([{'type': 'x', 'macro': 'nope'}], macros={'m': {}})], r"unknown macro 'nope'.*\['m'\]"),
    ([{'type': 'x', 'macro': 'm'}], "unknown macro 'm'; macros visible here: none"),
    ([_group([{'type': 'x', 'macro': 'p.yml'}], macros={})], "with `include:`"),
    ([_group([{'type': 'x', 'macro': 'b'}], macros={'b': {'macro': 'a'}, 'a': {}})], "unknown macro 'a'"),
    ({'macros': {'m': {}}, 'floor_plans': []}, 'no global macros'),
    ({'floor_plans': [{'macros': {'m': {}}, 'elements': []}]}, 'no global macros'),
    ([{'type': 'wall', 'macros': {'m': {}}}], 'defined in a group'),
    ([_group([], macros={'m': [1]})], "macro 'm' holds a mapping"),
    ([_group([], macros=[3])], 'macros list holds'),
    ([_group([], macros='missing.yml')], 'file not found'),
    ([_group([{'type': 'p.yml', 'macros': {}}], macros={})], 'takes no other keys'),
])
def test_macro_errors(tmp_path, content, error):
    _write(tmp_path / 'p.yml', [])
    with pytest.raises((ValueError, FileNotFoundError), match=error):
        _load(tmp_path, content)


def test_project_with_macros(tmp_path):
    created = _run(tmp_path, {'elements': [
        _group([
            {'type': 'dimension_arrow', 'label': 'a', 'macro': 'arrow'},
            {'type': 'dimension_arrow', 'label': 'b', 'macro': 'arrow', 'anchor_point': [4, 1]},
        ], macros={'arrow': {'length': 'len', 'anchor_point': [0, 'y']}}, vars={'len': 3, 'y': 2}),
    ]})
    arrows = {e.label: e for e in created if isinstance(e, DimensionArrow)}
    assert tuple(arrows['a'].anchor_point) == (0, 2) and tuple(arrows['b'].anchor_point) == (4, 1)
    assert arrows['a'].length == 3


@pytest.mark.parametrize('in_group', [False, True])
def test_unknown_parameter_error_names_element(tmp_path, in_group):
    arrow = _arrow('a', macro='m') if in_group else _arrow('a', bogus=1)
    elements = [_group([arrow], macros={'m': {'bogus': 1}})] if in_group else [arrow]
    with pytest.raises(ValueError, match=r"dimension_arrow 'a': unknown parameter 'bogus'.*`macro`"):
        _run(tmp_path, {'elements': elements})
