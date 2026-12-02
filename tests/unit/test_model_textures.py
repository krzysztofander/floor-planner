"""Unit tests: ``textures`` of external door / window models (frame and panel)."""

from pathlib import Path

import numpy as np
import pytest

from floor_planner.elements import (BalconyDoor, FenceGate, GlassDoor, GlassPanel, GlassSlope, SolidDoor1,
                                    Window90x120, WindowDoor, WindowSingleAny)
from floor_planner.elements.composite import Composite_FenceGateDouble, Composite_WindowDoorDouble
from floor_planner.elements.external.fixed_windows import Composite_WindowDouble
from floor_planner.elements.external_models import MODEL_FACE_MATERIALS, ExternalModelElement
from floor_planner.face_textures import MODEL_SCHEMA
from floor_planner.gltf_exporter import GLTFExporter

DOOR = dict(anchor_point=(2.0, 1.0), doorway_width=1.0, door_width=0.9, thickness=0.3)


def _materials(exporter, mesh_index=0):
    """{material name: material} of the primitives of a mesh."""
    return {exporter.materials[p['material']]['name']: exporter.materials[p['material']]
            for p in exporter.meshes[mesh_index]['primitives']}


def _texture_name(exporter, material):
    texture = material['pbrMetallicRoughness'].get('baseColorTexture')
    if texture is None:
        return None
    return Path(exporter.images[exporter.textures[texture['index']]['source']]['uri']).name


def _export(tmp_path, *elements):
    exporter = GLTFExporter(tmp_path)
    for element in elements:
        exporter.add_element(element)
    return exporter


# ── Element side ──────────────────────────────────────────────────────────────

def test_schema_and_mapped_classes():
    assert MODEL_SCHEMA.faces == ('frame', 'panel') and not MODEL_SCHEMA.allow_extras
    assert set(MODEL_FACE_MATERIALS.values()) == {'frame', 'panel'}
    for cls in (BalconyDoor, WindowDoor, SolidDoor1, GlassDoor, FenceGate, Window90x120, WindowSingleAny,
                GlassPanel, GlassSlope):
        assert cls._model_faces is MODEL_FACE_MATERIALS, cls


def test_every_model_material_is_mapped():
    """Each repository door / window model has only materials the mapping knows."""
    models = Path(__file__).resolve().parents[2] / 'models'
    for cls in (BalconyDoor, WindowDoor, SolidDoor1, GlassDoor, FenceGate, Window90x120, WindowSingleAny,
                GlassPanel, GlassSlope):
        mtl = (models / cls._registry_key / 'model.mtl').read_text()
        names = [line.split()[1] for line in mtl.splitlines() if line.startswith('newmtl')]
        assert names and set(names) <= set(MODEL_FACE_MATERIALS), (cls._registry_key, names)
        assert 'frame' in {MODEL_FACE_MATERIALS[n] for n in names}


@pytest.mark.parametrize('textures, error', [
    ({'top': {}}, r"unknown face\(s\) \['top'\]"),
    ({'extras': {'x': {}}}, 'unknown face'),
    ({'panel': {'scale_meters': 0.2}}, "'scale_meters' is not supported"),
    ({'default': {'scale_meters': 0.2}}, "'scale_meters' is not supported"),
    ({'frame': {'bogus': 1}}, 'unknown key'),
])
def test_invalid_textures(textures, error):
    with pytest.raises(ValueError, match=error):
        WindowDoor(**DOOR, textures=textures)


def test_model_without_face_mapping_takes_no_textures():
    class Plain(ExternalModelElement):
        _registry_key = 'window_door'

        def draw(self, ax):
            pass

    assert Plain((0, 0)).face_textures.is_empty()
    with pytest.raises(ValueError, match="takes no 'textures'"):
        Plain((0, 0), textures={'frame': {'diffuse': [1, 1, 1]}})


def test_composites_pass_textures_to_both_leaves():
    textures = {'frame': {'diffuse': [0.2, 0.2, 0.2]}}
    for composite in (Composite_WindowDoorDouble(**DOOR, textures=textures),
                      Composite_FenceGateDouble(**DOOR, textures=textures),
                      Composite_WindowDouble((0, 0), 0.3, textures=textures)):
        assert [leaf.face_textures.faces['frame'].diffuse for leaf in composite.getList()] == [(0.2, 0.2, 0.2)] * 2


# ── Export ────────────────────────────────────────────────────────────────────

def test_without_textures_the_model_materials_are_used(tmp_path):
    exporter = _export(tmp_path, WindowDoor(**DOOR))
    materials = _materials(exporter)
    assert set(materials) == {'frame_mat', 'glass_mat'}
    assert _texture_name(exporter, materials['frame_mat']) == 'light-brown-plain.jpg'


def test_frame_and_panel_overridden(tmp_path):
    door = WindowDoor(**DOOR, textures={'frame': {'texture': 'wood/wood93.jpg'},
                                        'panel': {'texture': None, 'opacity': 0.4, 'diffuse': [0.8, 0.9, 1.0]}})
    exporter = _export(tmp_path, door)
    materials = _materials(exporter)
    assert set(materials) == {'window_door_frame_material', 'window_door_panel_material'}
    frame, panel = materials['window_door_frame_material'], materials['window_door_panel_material']
    assert _texture_name(exporter, frame) == 'wood93.jpg'
    assert _texture_name(exporter, panel) is None
    assert panel['alphaMode'] == 'BLEND'
    assert panel['pbrMetallicRoughness']['baseColorFactor'] == pytest.approx([0.8, 0.9, 1.0, 0.4])
    # Animated like before: the mesh hangs on the animation node
    assert exporter.nodes[1]['mesh'] == 0 and 'animation' in exporter.nodes[1]['extras']


def test_unset_properties_fall_back_to_the_materials_mtl_entry(tmp_path):
    exporter = _export(tmp_path, WindowDoor(**DOOR, textures={'frame': {'diffuse': [0.5, 0.5, 0.5]}}))
    materials = _materials(exporter)
    frame, panel = materials['window_door_frame_material'], materials['window_door_panel_material']
    # frame: colour from YAML, texture still the .mtl's map_Kd
    assert frame['pbrMetallicRoughness']['baseColorFactor'] == pytest.approx([0.5, 0.5, 0.5, 1.0])
    assert _texture_name(exporter, frame) == 'light-brown-plain.jpg'
    # panel: nothing set, so its own .mtl entry (glass, d 0.95)
    assert _texture_name(exporter, panel) == 'shower-plain.png'
    assert panel['alphaMode'] == 'BLEND'
    assert panel['pbrMetallicRoughness']['baseColorFactor'][3] == pytest.approx(0.95)


def test_default_applies_to_both_parts_and_class_defaults_work(tmp_path):
    class TintedDoor(WindowDoor):
        _default_textures = {'panel': {'opacity': 0.3}}

    exporter = _export(tmp_path, TintedDoor(**DOOR, textures={'default': {'diffuse': [1.0, 0.0, 0.0]}}))
    materials = _materials(exporter)
    assert materials['window_door_frame_material']['pbrMetallicRoughness']['baseColorFactor'] == [1.0, 0.0, 0.0, 1.0]
    assert materials['window_door_panel_material']['pbrMetallicRoughness']['baseColorFactor'] == \
        pytest.approx([1.0, 0.0, 0.0, 0.3])


def test_scale_relative_multiplies_the_model_uvs(tmp_path):
    captured = []
    exporter = GLTFExporter(tmp_path)
    original = exporter.buffer_builder.add_data

    def record(data, *args, **kwargs):
        captured.append(np.asarray(data))
        return original(data, *args, **kwargs)

    exporter.buffer_builder.add_data = record
    exporter.add_element(WindowDoor(**DOOR))
    exporter.add_element(WindowDoor(**DOOR, textures={'panel': {'scale_relative': 3}}))
    uv_sets = [a for a in captured if a.ndim == 2 and a.shape[1] == 2]
    assert len(uv_sets) == 4                      # frame + panel, twice
    assert uv_sets[0].max() == pytest.approx(1.0) and uv_sets[1].max() == pytest.approx(1.0)
    assert uv_sets[2].max() == pytest.approx(1.0)   # frame unchanged
    assert uv_sets[3].max() == pytest.approx(3.0)   # panel repeats 3 x 3


def test_meshes_shared_per_look(tmp_path):
    wood = {'frame': {'texture': 'wood/wood93.jpg'}}
    exporter = _export(tmp_path, WindowDoor(**DOOR), WindowDoor(**DOOR), WindowDoor(**DOOR, textures=wood),
                       WindowDoor(**DOOR, textures=wood), WindowDoor(**DOOR, textures={'frame': {'texture': 'wood/pear_wood.jpg'}}))
    assert len(exporter.meshes) == 3
    assert [m['name'] for m in exporter.materials] == ['frame_mat', 'glass_mat', 'window_door_frame_material',
                                                       'window_door_panel_material', 'window_door_frame_material_1']


def test_fence_gate_without_the_chain_link_image(tmp_path):
    exporter = _export(tmp_path, FenceGate(**DOOR, textures={'panel': {'texture': None, 'diffuse': [0.3, 0.3, 0.3]},
                                                            'frame': {'diffuse': [0.1, 0.1, 0.1]}}))
    materials = _materials(exporter)
    assert _texture_name(exporter, materials['fence_gate_panel_material']) is None
    assert _texture_name(exporter, materials['fence_gate_frame_material']) == 'green-medium-green-shrub.jpg'


def test_textures_only_for_obj_models(tmp_path, monkeypatch):
    door = WindowDoor(**DOOR, textures={'frame': {'diffuse': [1, 1, 1]}})
    monkeypatch.setattr(type(door), 'get_model_format', lambda self: 'gltf')
    with pytest.raises(ValueError, match='only for OBJ models'):
        _export(tmp_path, door)
