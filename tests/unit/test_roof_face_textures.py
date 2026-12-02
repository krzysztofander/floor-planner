"""Unit tests: per-face ``textures`` on roofs (fine-grained-textures-for-roofs)."""

import math

import numpy as np
import pytest

from floor_planner.elements import (GableRoof, HippedRoof, SingleSlopeRoof, HippedRoofOctantLeft,
                                    HippedRoofOctantRight, HippedInternalOctantLeft, HippedInternalOctantRight)
from floor_planner.gltf_exporter import GLTFExporter

ONE_SLOPE = [SingleSlopeRoof, HippedRoofOctantLeft, HippedRoofOctantRight,
             HippedInternalOctantLeft, HippedInternalOctantRight]
ALL_ROOFS = [GableRoof, HippedRoof, *ONE_SLOPE]


def _outer_direction(roof, face):
    """Plan direction (degrees, counter-clockwise from +x) the outer surface of ``face`` faces."""
    vertices, indices, face_groups = roof.generate_vertices_and_indices()
    a, b, c = (np.array(vertices[i]) for i in indices[face_groups[face][0]])
    normal = np.cross(b - a, c - a)
    return math.degrees(math.atan2(normal[2], normal[0])) % 360   # plan (x, y) = 3D (x, z)


def _same_direction(a, b):
    return abs((a - b + 180) % 360 - 180) < 1e-6


# ── Geometry face groups ──────────────────────────────────────────────────────

@pytest.mark.parametrize('cls, size', [(GableRoof, (10, 6)), (GableRoof, (6, 10)), (HippedRoof, (10, 6)),
                                       (HippedRoof, (6, 10)), (HippedRoof, (6, 6)), *[(c, (4, 3)) for c in ONE_SLOPE]])
def test_every_triangle_in_exactly_one_face(cls, size):
    roof = cls(anchor_point=(1, 2), size=size)
    _, indices, face_groups = roof.generate_vertices_and_indices()
    faces = roof._face_schema.faces
    assert set(faces) <= set(face_groups)
    assert sorted(t for face in faces for t in face_groups[face]) == list(range(len(indices)))
    slope_faces = [f for f in faces if f not in ('underside', 'edges')]
    assert sorted(face_groups['slopes']) == sorted(t for f in slope_faces for t in face_groups[f])
    assert sorted(face_groups['all']) == list(range(len(indices)))


@pytest.mark.parametrize('cls, size', [(GableRoof, (10, 6)), (GableRoof, (6, 10)), (HippedRoof, (10, 6)),
                                       (HippedRoof, (6, 10)), (HippedRoof, (6, 6)), *[(c, (4, 3)) for c in ONE_SLOPE]])
def test_slopes_face_up_and_underside_down(cls, size):
    """The outer surface is seen from above, the underside from below (back faces are culled)."""
    roof = cls(anchor_point=(1, 2), size=size)
    vertices, indices, face_groups = roof.generate_vertices_and_indices()

    def normal_y(tri):
        a, b, c = (np.array(vertices[i]) for i in indices[tri])
        return np.cross(b - a, c - a)[1]

    assert all(normal_y(t) > 0 for t in face_groups['slopes'])
    assert all(normal_y(t) < 0 for t in face_groups['underside'])


@pytest.mark.parametrize('angle', [0, 90, 180, 270, 30])
def test_gable_sides_with_ridge_along_x(angle):
    roof = GableRoof(anchor_point=(1, 2), size=(10, 6), orientation_angle=angle)
    assert _same_direction(_outer_direction(roof, 'slope_side_a'), angle - 90)
    assert _same_direction(_outer_direction(roof, 'slope_side_b'), angle + 90)


def test_gable_sides_with_ridge_along_z():
    roof = GableRoof(anchor_point=(1, 2), size=(6, 10))     # no orientation_angle, x < z
    assert _same_direction(_outer_direction(roof, 'slope_side_a'), 180)   # left
    assert _same_direction(_outer_direction(roof, 'slope_side_b'), 0)     # right


@pytest.mark.parametrize('size', [(10, 6), (6, 10), (6, 6)])
@pytest.mark.parametrize('angle', [0, 90, 30])
def test_hipped_slope_names_follow_facing_direction(size, angle):
    roof = HippedRoof(anchor_point=(1, 2), size=size, orientation_angle=angle)
    expected = {'slope_front': angle - 90, 'slope_back': angle + 90, 'slope_left': angle + 180, 'slope_right': angle}
    for face, direction in expected.items():
        assert _same_direction(_outer_direction(roof, face), direction), face


# ── Validation and resolution ─────────────────────────────────────────────────

@pytest.mark.parametrize('cls, textures', [
    (GableRoof, {'slope_front': {}}),
    (GableRoof, {'slope': {}}),
    (HippedRoof, {'slope_side_a': {}}),
    (HippedRoofOctantLeft, {'slope_side_a': {}}),
    (SingleSlopeRoof, {'top': {}}),
    (GableRoof, {'sides': {}}),
    (GableRoof, {'extras': {'ridge': {}}}),
    (GableRoof, {'underside': {'scale_meters': 0}}),
])
def test_invalid_textures(cls, textures):
    with pytest.raises(ValueError):
        cls(anchor_point=(0, 0), size=(4, 3), textures=textures)


def _resolved(roof, tmp_path):
    exporter = GLTFExporter(tmp_path)
    return exporter._resolve_element_faces(roof, [*roof._face_schema.faces, 'default'])


def test_resolution_order(tmp_path):
    roof = GableRoof(anchor_point=(0, 0), size=(10, 6), orientation_angle=0, textures={
        'default': {'shininess': 1}, 'slopes': {'shininess': 2}, 'slope_side_b': {'shininess': 3}})
    resolved = _resolved(roof, tmp_path)
    assert resolved['slope_side_b'].shininess == 3
    assert resolved['slope_side_a'].shininess == 2
    assert resolved['underside'].shininess == 1
    assert resolved['edges'].shininess == 1


@pytest.mark.parametrize('cls', ALL_ROOFS)
def test_class_default_is_3m_tiles(cls, tmp_path):
    resolved = _resolved(cls(anchor_point=(0, 0), size=(4, 3)), tmp_path)
    assert {(r.scale_mode, r.scale_value) for r in resolved.values()} == {('meters', 3.0)}


def test_scale_can_be_overridden_per_face(tmp_path):
    roof = SingleSlopeRoof(anchor_point=(0, 0), size=(4, 3), textures={'underside': {'scale_relative': 1.0}})
    resolved = _resolved(roof, tmp_path)
    assert (resolved['underside'].scale_mode, resolved['underside'].scale_value) == ('relative', 1.0)
    assert (resolved['slope'].scale_mode, resolved['slope'].scale_value) == ('meters', 3.0)


# ── Export ────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('cls', ALL_ROOFS)
def test_without_textures_one_primitive(cls, tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(cls(anchor_point=(0, 0), size=(4, 3)))
    (mesh,) = exporter.meshes
    assert len(mesh['primitives']) == 1
    assert [m['name'] for m in exporter.materials] == [f'{exporter.materials[0]["name"].rsplit("_material", 1)[0]}_material']


def test_per_face_materials(tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(GableRoof(anchor_point=(0, 0), size=(10, 6), orientation_angle=0, textures={
        'slope_side_b': {'diffuse': [0.1, 0.1, 0.8]},
        'underside': {'texture': None, 'diffuse': [0.9, 0.9, 0.9]},
        'edges': {'texture': None, 'diffuse': [0.2, 0.2, 0.2]},
    }))
    (mesh,) = exporter.meshes
    # side a (from .mtl), side b, underside, edges
    assert len(mesh['primitives']) == 4
    assert len({p['material'] for p in mesh['primitives']}) == 4
    untextured = [m for m in exporter.materials if 'baseColorTexture' not in m['pbrMetallicRoughness']]
    assert len(untextured) == 2


def _face_uvs(roof, face, tmp_path):
    exporter = GLTFExporter(tmp_path)
    vertices, indices, face_groups = roof.generate_vertices_and_indices()
    resolved = exporter._resolve_element_faces(roof, [*roof._face_schema.faces, 'default'])
    _, remapped, texcoords = exporter._generate_downhill_uvs_expanded(roof, vertices, indices, face_groups, resolved)
    return np.array([texcoords[i] for tri in face_groups[face] for i in remapped[tri]])


def test_scale_relative_stretches_each_plane(tmp_path):
    roof = SingleSlopeRoof(anchor_point=(0, 0), size=(4, 3), height=1.5, orientation_angle=0,
                           textures={'slope': {'scale_relative': 2.0}})
    uvs = _face_uvs(roof, 'slope', tmp_path)
    assert uvs[:, 0].min() == pytest.approx(0.0) and uvs[:, 0].max() == pytest.approx(2.0)
    assert uvs[:, 1].max() == pytest.approx(1.0) and uvs[:, 1].min() == pytest.approx(-1.0)


def test_scale_meters_along_the_slope(tmp_path):
    roof = SingleSlopeRoof(anchor_point=(0, 0), size=(4, 3), height=1.5, orientation_angle=0,
                           textures={'underside': {'scale_meters': 0.5}})
    uvs = _face_uvs(roof, 'underside', tmp_path)
    assert uvs[:, 0].max() - uvs[:, 0].min() == pytest.approx(4 / 0.5)
    assert uvs[:, 1].max() - uvs[:, 1].min() == pytest.approx(math.hypot(3, 1.5) / 0.5)
    assert uvs[:, 1].max() == pytest.approx(1.0)        # image bottom at the low eave
