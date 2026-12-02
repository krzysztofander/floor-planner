"""Unit tests: fence_gate (floor_planner/elements/landscaping/hardscape.py, models/fence_gate)."""

import importlib.util
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pytest

from floor_planner.elements import Fence, FenceGate, FencePost, WindowDoor
from floor_planner.elements.composite import Composite_FenceGateDouble, Composite_WindowDoorDouble
from floor_planner.elements.registry import create_elements_registry
from floor_planner.gltf_exporter import GLTFExporter

REPO = Path(__file__).resolve().parents[2]
MODEL_DIR = REPO / 'models' / 'fence_gate'
PARAMS = dict(anchor_point=(2.0, 1.0), doorway_width=1.0, door_width=0.9, thickness=0.1)


def _map_kd(mtl_path: Path) -> dict[str, str]:
    """material name -> map_Kd texture of an .mtl file."""
    textures, current = {}, None
    for line in mtl_path.read_text().splitlines():
        if line.startswith('newmtl '):
            current = line.split(None, 1)[1].strip()
        elif line.startswith('map_Kd ') and current:
            textures[current] = line.split(None, 1)[1].strip()
    return textures


def test_registered_like_a_door():
    registry = create_elements_registry()
    assert registry['fence_gate'] is FenceGate
    assert issubclass(FenceGate, WindowDoor)
    assert FenceGate._registry_key == 'fence_gate' and FenceGate._requires_external_model
    assert FenceGate.default_layer == Fence.default_layer == FencePost.default_layer


def test_model_files_and_dimensions():
    assert (MODEL_DIR / 'model.obj').is_file() and (MODEL_DIR / 'model.mtl').is_file()
    metadata = json.loads((MODEL_DIR / 'model.transform.json').read_text())
    assert metadata['registry_key'] == 'fence_gate'
    assert metadata['dimensions'] == {'width': 0.9, 'length': 0.9, 'height': 1.8}
    gate = FenceGate(**PARAMS)
    assert gate.has_external_model() and gate.model_path == MODEL_DIR / 'model.obj'
    assert (gate.width, gate.height) == pytest.approx((0.9, 1.8))
    assert gate.length == PARAMS['doorway_width']          # like every door model: the 2D doorway


def test_textures_are_those_of_fence_and_fence_post():
    textures = _map_kd(MODEL_DIR / 'model.mtl')
    fence = _map_kd(REPO / 'models' / 'procedural' / 'fence' / 'fence.mtl')
    post = _map_kd(REPO / 'models' / 'procedural' / 'fence_post' / 'fence_post.mtl')
    assert textures == {'post_mat': post['fence_post'], 'mesh_mat': fence['fence']}
    for texture in textures.values():
        assert (REPO / 'textures' / texture).is_file()


def test_model_geometry(tmp_path):
    """Five round bars (two uprights, two rails, one diagonal) and a mesh panel, inside the frame space."""
    # The committed model is what scripts/gen_fence_gate_obj.py generates
    spec = importlib.util.spec_from_file_location('gen_fence_gate_obj', REPO / 'scripts' / 'gen_fence_gate_obj.py')
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    generator.build().write(tmp_path / 'model.obj', generator.HEADER)
    assert (tmp_path / 'model.obj').read_text() == (MODEL_DIR / 'model.obj').read_text()

    groups = {name: (vertices, normals, faces)
              for name, vertices, normals, _, faces in GLTFExporter(tmp_path)._parse_obj_by_materials(MODEL_DIR / 'model.obj')}
    assert set(groups) == {'post_mat', 'mesh_mat'}
    bars, bar_normals, faces = groups['post_mat']
    metadata = json.loads((MODEL_DIR / 'model.transform.json').read_text())
    for vertices, _, _ in groups.values():
        assert (vertices.min(axis=0) >= np.array(metadata['bounding_box']['min']) - 1e-6).all()
        assert (vertices.max(axis=0) <= np.array(metadata['bounding_box']['max']) + 1e-6).all()
    assert bars.min(axis=0)[[0, 1]] == pytest.approx([0.0, 0.0], abs=1e-6)
    assert bars.max(axis=0)[[0, 1]] == pytest.approx([0.9, 1.8], abs=1e-6)
    # Five bars: each a ring of SEGMENTS+1 vertices at both ends plus two capped ends (centre + ring)
    segments = generator.SEGMENTS
    assert len(bars) == 5 * (2 * (segments + 1) + 2 * (segments + 2))
    # Uprights span the full height at both edges; rails span the width at the bottom and the top
    x, y = bars[:, 0], bars[:, 1]
    for edge in (x < 0.071, x > 0.829):
        assert y[edge].min() == pytest.approx(0.0, abs=1e-6) and y[edge].max() == pytest.approx(1.8, abs=1e-6)
    for rail in ((y > 0.0) & (y < 0.071), (y > 1.729) & (y < 1.8)):
        assert x[rail].min() <= 0.07 + 1e-6 and x[rail].max() >= 0.83 - 1e-6
    # The diagonal brace is the only bar with slanted normals (not along X or Y)
    slanted = (np.abs(bar_normals[:, 0]) > 0.3) & (np.abs(bar_normals[:, 1]) > 0.3)
    assert slanted.any()
    assert bars[slanted][:, 0].min() < 0.15 and bars[slanted][:, 0].max() > 0.75
    # Mesh panel: a thin box filling the frame
    mesh, _, mesh_faces = groups['mesh_mat']
    assert len(mesh_faces) == 12
    assert mesh.min(axis=0) == pytest.approx([0.07, 0.07, 0.05], abs=1e-6)
    assert mesh.max(axis=0) == pytest.approx([0.83, 1.73, 0.07], abs=1e-6)
    # Outward normals: the OBJ writes one normal per vertex; every face normal agrees with it
    for name, vertices, normals, _, faces in GLTFExporter(tmp_path)._parse_obj_by_materials(MODEL_DIR / 'model.obj'):
        a, b, c = (vertices[faces[:, i]] for i in range(3))
        face_normals = np.cross(b - a, c - a)
        assert (np.einsum('ij,ij->i', face_normals, normals[faces[:, 0]]) > 0).all(), name


@pytest.mark.parametrize('extra', [{}, {'to_the_right': True, 'opening_outside': True, 'orientation_angle': 90}])
def test_2d_and_animation_same_as_window_door(extra):
    gate = FenceGate(**PARAMS, **extra)
    door = WindowDoor(**PARAMS, **extra)
    assert gate.animation == door.animation
    assert gate.secondary_normalization == door.secondary_normalization
    for getter in ('get_doorway_width', 'get_door_width', 'get_to_the_right'):
        assert getattr(gate, getter)() == getattr(door, getter)()
    patches = []
    for element in (gate, door):
        _, ax = plt.subplots()
        element.draw(ax)
        patches.append([(type(p).__name__, np.round(p.get_verts()[:4], 6).tolist()) for p in ax.patches])
        plt.close()
    assert patches[0] == patches[1] and patches[0]


def test_3d_export_uses_the_gate_model_with_a_swing_animation(tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(FenceGate(**PARAMS))
    assert [n['name'] for n in exporter.nodes] == ['fence_gate_000_placement', 'fence_gate_001_anim']
    assert exporter.nodes[1]['extras']['animation'] == FenceGate(**PARAMS).animation
    assert exporter.nodes[1]['mesh'] == 0
    (mesh,) = exporter.meshes
    # One primitive per material: the bars and the mesh panel, each with its own texture
    assert len(mesh['primitives']) == 2
    materials = [exporter.materials[p['material']] for p in mesh['primitives']]
    assert len({m['name'] for m in materials}) == 2
    uris = {Path(exporter.images[exporter.textures[m['pbrMetallicRoughness']['baseColorTexture']['index']]['source']]['uri']).name
            for m in materials}
    assert uris == {'chainlink.png', 'green-medium-green-shrub.jpg'}


# ── Composite_FenceGateDouble ─────────────────────────────────────────────────

DOUBLE = dict(anchor_point=(2.0, 1.0), doorway_width=2.0, door_width=1.8, thickness=0.15, orientation_angle=90)


def _patches_of(element):
    _, ax = plt.subplots()
    element.draw(ax)
    patches = list(ax.patches)
    plt.close()
    return patches


def test_double_gate_registered_like_the_double_window_door():
    registry = create_elements_registry()
    assert registry['composite_fence_gate_double'] is Composite_FenceGateDouble
    assert issubclass(Composite_FenceGateDouble, Composite_WindowDoorDouble)
    assert Composite_FenceGateDouble.default_layer == Fence.default_layer


def test_double_gate_is_two_half_width_leaves():
    double = Composite_FenceGateDouble(**DOUBLE, label='g')
    leaves = double.getList()
    assert [type(leaf) for leaf in leaves] == [FenceGate, FenceGate]
    assert [leaf.get_doorway_width() for leaf in leaves] == [1.0, 1.0]
    assert [leaf.get_door_width() for leaf in leaves] == pytest.approx([0.9, 0.9])
    assert [leaf.get_to_the_right() for leaf in leaves] == [False, True]
    assert {leaf.get_layer() for leaf in leaves} == {Fence.default_layer}
    # Same geometry as the double window door: anchors and animations agree leaf by leaf
    doors = Composite_WindowDoorDouble(**DOUBLE, label='g').getList()
    for leaf, door in zip(leaves, doors):
        assert tuple(leaf.anchor_point) == pytest.approx(tuple(door.anchor_point))
        assert leaf.animation == door.animation
    assert len(_patches_of(double)) == 2 * len(_patches_of(FenceGate(**PARAMS)))


def test_double_gate_3d_export(tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(Composite_FenceGateDouble(**DOUBLE))
    names = [n['name'] for n in exporter.nodes]
    assert [n for n in names if n.endswith('_placement')] == ['fence_gate_000_placement', 'fence_gate_002_placement']
    assert len([n for n in exporter.nodes if 'animation' in n.get('extras', {})]) == 2
