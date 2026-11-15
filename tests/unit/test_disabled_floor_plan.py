"""Unit tests: ``disabled: true`` on a floor plan (floor_planner/runner.py)."""

import pytest
import yaml

from floor_planner.runner import run_project


def _project(tmp_path, floor_plans, **project):
    config = tmp_path / 'project.yml'
    config.write_text(yaml.safe_dump({
        'project': {'dpi': 50, 'pdf_file': 'plans.pdf', 'png_dir': 'png', 'visualisation_dir': '3d', **project},
        'default_layout': {'bottom_left_corner': [0, 0], 'top_right_corner': [5, 5],
                           'scale_numerator': 1, 'scale_denominator': 100},
        'floor_plans': floor_plans,
    }, sort_keys=False))
    return config


def _plan(title, **extra):
    return {'title': {'text': title, 'font_size': 10}, 'elements': [
        {'type': 'wall', 'anchor_point': [1, 1], 'length': 2, 'thickness': 0.2, 'label': f'wall of {title}'}], **extra}


def test_disabled_floor_plan_is_skipped_everywhere(tmp_path, capsys):
    config = _project(tmp_path, [_plan('Ground'), _plan('Attic', disabled=True), _plan('Roof', disabled=False)])
    result = run_project(config)
    out = capsys.readouterr().out
    assert "Floor plan 'Attic' disabled in floor plan options" in out
    assert [fp.title for fp in result.project.floor_plans] == ['Ground', 'Roof']
    assert [p.name for p in result.png_files] == ['Ground.png', 'Roof.png']
    assert [p.stem for p in result.gltf_files] == ['Ground', 'Roof']
    assert not (tmp_path / '3d' / 'Attic').exists()
    report = result.report_file.read_text()
    assert 'wall of Ground' in report and 'wall of Attic' not in report


def test_disabled_floor_plan_without_title_is_named_by_index(tmp_path, capsys):
    plans = [_plan('Ground'), {'disabled': True, 'elements': [{'type': 'nonsense_type'}]}]
    run_project(_project(tmp_path, plans))
    assert "Floor plan 'floor_plan_1' disabled in floor plan options" in capsys.readouterr().out


def test_disabled_must_be_a_bool(tmp_path):
    with pytest.raises(ValueError, match=r"floor_plans\[0\]\.disabled: expected true or false, got 'yes'"):
        run_project(_project(tmp_path, [_plan('Ground', disabled='yes')]))
