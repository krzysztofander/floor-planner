"""Unit tests: ``textures`` of circular elements (CircularGeometry3D: top, bottom, side)."""

import math

import pytest

from floor_planner.elements import CircularElement
from floor_planner.elements.registry import create_elements_registry
from floor_planner.face_textures import CIRCULAR_SCHEMA, FaceTexturesMixin
from floor_planner.gltf_exporter import GLTFExporter

CIRCULAR_TYPES = ['generic_tank', 'fence_post', 'gazebo', 'fountain', 'tree', 'shrub']


def _post(**kwargs):
    registry = create_elements_registry()
    params = dict(anchor_point=(1.0, 2.0), diameter=0.5, height=2.0)
    params.update(kwargs)
    return registry['fence_post'](**params)


@pytest.mark.parametrize('type_name', CIRCULAR_TYPES)
def test_circular_types_accept_textures(type_name):
    cls = create_elements_registry()[type_name]
    assert issubclass(cls, CircularElement)
    element = cls(anchor_point=(0, 0), diameter=1.0, textures={'side': {'shininess': 3}})
    assert isinstance(element, FaceTexturesMixin)
    assert element.get_face_textures().schema is CIRCULAR_SCHEMA
    assert element.get_face_textures().faces['side'].shininess == 3


def test_chain_face_then_default():
    textures = _post(textures={'default': {'shininess': 1}, 'top': {'shininess': 2}}).get_face_textures()
    assert [spec.shininess for spec in textures.chain('top')] == [2, 1]
    assert textures.chain('side')[-1].shininess == 1


@pytest.mark.parametrize('textures', [
    {'sides': {}},                                   # box group, the circular face is 'side'
    {'front': {}},                                   # box face
    {'extras': {'x': {}}},                           # no extras
    {'side': {'unknown': 1}},                        # unknown key of an entry
])
def test_invalid_textures(textures):
    with pytest.raises(ValueError):
        _post(textures=textures)


def test_face_groups():
    element = _post(textures=None)
    _, indices, face_groups = element.generate_vertices_and_indices()
    segments = element.CIRCLE_SEGMENTS
    assert len(face_groups['top']) == len(face_groups['bottom']) == segments
    assert len(face_groups['side']) == 2 * segments
    assert 'sides' not in face_groups
    assert sorted(face_groups['top'] + face_groups['bottom'] + face_groups['side']) == list(range(len(indices)))


def _export_uvs(tmp_path, element):
    exporter = GLTFExporter(tmp_path)
    vertices, indices, face_groups = element.generate_vertices_and_indices()
    resolved = exporter._resolve_element_faces(element, ['top', 'bottom', 'side', 'default'])
    expanded, remapped, texcoords = exporter._generate_cylinder_uvs_expanded(vertices, indices, face_groups, resolved)
    assert len(remapped) == len(indices)
    assert len(expanded) == len(texcoords) == 3 * len(indices)
    return remapped, texcoords, face_groups


def _face_uvs(remapped, texcoords, face_groups, name):
    return [texcoords[i] for tri in face_groups[name] for i in remapped[tri]]


def test_default_scale_is_one_metre(tmp_path):
    # Sizes are a hair off the nominal ones: the cylinder is expanded against z-fighting
    element = _post()
    remapped, texcoords, face_groups = _export_uvs(tmp_path, element)
    side = _face_uvs(remapped, texcoords, face_groups, 'side')
    assert max(u for u, _ in side) == pytest.approx(math.pi * 0.5, rel=1e-3)   # circumference / 1 m
    assert max(v for _, v in side) == pytest.approx(2.0)             # height / 1 m
    top = _face_uvs(remapped, texcoords, face_groups, 'top')
    assert min(u for u, _ in top) == pytest.approx(0.0)
    assert max(u for u, _ in top) == pytest.approx(0.5, rel=1e-3)     # diameter / 1 m


def test_side_wraps_without_seam(tmp_path):
    element = _post(textures={'side': {'scale_relative': 3.0}})
    remapped, texcoords, face_groups = _export_uvs(tmp_path, element)
    segments = element.CIRCLE_SEGMENTS
    step = 3.0 / segments
    for tri in face_groups['side']:
        us = [texcoords[i][0] for i in remapped[tri]]
        assert max(us) - min(us) == pytest.approx(step)              # one segment wide, also the last one
    side = _face_uvs(remapped, texcoords, face_groups, 'side')
    assert max(u for u, _ in side) == pytest.approx(3.0)
    assert max(v for _, v in side) == pytest.approx(3.0)


def test_face_scales_are_independent(tmp_path):
    element = _post(textures={'default': {'scale_meters': 0.25}, 'side': {'scale_relative': 1.0}})
    remapped, texcoords, face_groups = _export_uvs(tmp_path, element)
    bottom = _face_uvs(remapped, texcoords, face_groups, 'bottom')
    assert max(u for u, _ in bottom) == pytest.approx(2.0, rel=1e-3)     # 0.5 m / 0.25 m
    side = _face_uvs(remapped, texcoords, face_groups, 'side')
    assert max(u for u, _ in side) == pytest.approx(1.0)


def test_export_per_face_materials(tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(_post(textures={'top': {'diffuse': [1.0, 0.0, 0.0]},
                                         'bottom': {'diffuse': [0.0, 1.0, 0.0]}}))
    (mesh,) = exporter.meshes
    assert len(mesh['primitives']) == 3
    assert len({p['material'] for p in mesh['primitives']}) == 3


def test_export_without_textures_uses_one_material(tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(_post())
    (mesh,) = exporter.meshes
    assert len(mesh['primitives']) == 1
