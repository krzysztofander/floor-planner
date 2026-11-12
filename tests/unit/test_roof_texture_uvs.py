"""Unit tests: roof textures stay upright, image bottom at the lowest point (GLTFExporter._generate_downhill_uvs_expanded)."""

import numpy as np
import pytest

from floor_planner.elements import (GableRoof, HippedRoof, SingleSlopeRoof, HippedRoofOctantLeft,
                                    HippedRoofOctantRight, HippedInternalOctantLeft, HippedInternalOctantRight)
from floor_planner.gltf_exporter import GLTFExporter

ROOFS = [
    (GableRoof, {'size': (10, 6), 'orientation_angle': 0}),
    (GableRoof, {'size': (10, 6), 'orientation_angle': 90, 'extension_a': 0.5}),
    (GableRoof, {'size': (6, 10)}),
    (HippedRoof, {'size': (10, 6), 'orientation_angle': 30}),
    (SingleSlopeRoof, {'size': (8, 6), 'orientation_angle': 200}),
    (HippedRoofOctantLeft, {'size': (5, 5), 'orientation_angle': 90}),
    (HippedRoofOctantRight, {'size': (5, 5), 'orientation_angle': 0}),
    (HippedInternalOctantLeft, {'size': (5, 5), 'orientation_angle': 180}),
    (HippedInternalOctantRight, {'size': (5, 5), 'orientation_angle': 270}),
]


def _uvs(roof, tmp_path):
    """UVs as the exporter makes them: faces resolved from the roof's textures and class default."""
    vertices, indices, face_groups = roof.generate_vertices_and_indices()
    exporter = GLTFExporter(tmp_path)
    resolved = exporter._resolve_element_faces(roof, [*roof._face_schema.faces, 'default'])
    return exporter._generate_downhill_uvs_expanded(roof, vertices, indices, face_groups, resolved)


def _triangles(expanded, remapped, texcoords):
    for tri in remapped:
        points = [np.array(expanded[i]) for i in tri]
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        if np.linalg.norm(normal) < 1e-12:
            continue
        yield points, [np.array(texcoords[i]) for i in tri], normal / np.linalg.norm(normal)


@pytest.mark.parametrize('cls, kwargs', ROOFS)
def test_image_is_upright_on_every_face(cls, kwargs, tmp_path):
    roof = cls(anchor_point=(3.0, 4.0), height=2.0, **kwargs)
    scale = 3.0   # class default: scale_meters 3.0
    for points, uvs, normal in _triangles(*_uvs(roof, tmp_path)):
        if abs(normal[1]) > 0.999:
            continue  # horizontal faces have no "down"
        up = np.array([0.0, 1.0, 0.0]) - normal[1] * normal
        up /= np.linalg.norm(up)
        right = np.cross(up, normal)
        for k in (1, 2):
            d_pos, d_uv = points[k] - points[0], uvs[k] - uvs[0]
            # V falls going up the slope (glTF: V grows towards the image bottom), U grows to the right
            assert d_uv[1] == pytest.approx(-np.dot(d_pos, up) / scale, abs=1e-9)
            assert d_uv[0] == pytest.approx(np.dot(d_pos, right) / scale, abs=1e-9)


@pytest.mark.parametrize('cls, kwargs', ROOFS)
def test_image_bottom_at_bottom_line_of_each_slope(cls, kwargs, tmp_path):
    """Image bottom (V = 1) on the slope's lowest point, but not below the base level (eave extensions)."""
    roof = cls(anchor_point=(3.0, 4.0), height=2.0, **kwargs)
    expanded, remapped, texcoords = _uvs(roof, tmp_path)
    # Outer (weather) surface triangles: normals pointing up
    outer = [(points, uvs) for points, uvs, normal in _triangles(expanded, remapped, texcoords)
             if normal[1] > 0.01]
    assert outer
    base = roof.v_anchor + roof.roof_thickness
    bottom = max(min(p[1] for points, _ in outer for p in points), base)
    for points, uvs in outer:
        for point, uv in zip(points, uvs):
            if point[1] == pytest.approx(bottom, abs=1e-9):
                assert uv[1] == pytest.approx(1.0)
            elif point[1] > bottom:
                assert uv[1] < 1.0
            else:
                assert uv[1] > 1.0     # extension below the base level


ADJACENT = [
    # (roof class, kwargs of the extended roof, kwargs of its neighbour along the ridge)
    (GableRoof, {'orientation_angle': 0, 'size': (10, 6), 'extension_a': 0.8, 'extension_b': 0.3},
     {'orientation_angle': 0, 'size': (10, 6)}),
    (SingleSlopeRoof, {'orientation_angle': 0, 'size': (10, 6), 'extension': 0.7},
     {'orientation_angle': 0, 'size': (10, 6)}),
]


@pytest.mark.parametrize('cls, extended, plain', ADJACENT)
def test_extended_and_plain_roof_side_by_side_are_aligned(cls, extended, plain, tmp_path):
    """Two roofs along the ridge, one with eave extensions: the textures meet without a step."""
    first = cls(anchor_point=(0.0, 0.0), height=2.0, **extended)
    second = cls(anchor_point=(10.0, 0.0), height=2.0, **plain)
    uv_at = []
    for roof in (first, second):
        expanded, remapped, texcoords = _uvs(roof, tmp_path)
        # Millimetre keys: each element gets a tiny unique v_anchor offset (z-fighting guard)
        uv_at.append({(tuple(np.round(points[k], 3)), tuple(np.round(normal, 4))): uvs[k]
                      for points, uvs, normal in _triangles(expanded, remapped, texcoords)
                      if normal[1] > 0.01 for k in range(3)})
    shared = set(uv_at[0]) & set(uv_at[1])
    assert shared, "the roofs share no corner of a slope"
    for key in shared:
        assert uv_at[0][key] == pytest.approx(uv_at[1][key], abs=1e-4), key


def test_gable_slope_has_no_seam_between_its_triangles(tmp_path):
    roof = GableRoof(anchor_point=(0, 0), size=(10, 6), height=2.0, orientation_angle=0)
    expanded, remapped, texcoords = _uvs(roof, tmp_path)
    # The same corner of one plane gets the same UV in every triangle of that plane
    seen = {}
    for points, uvs, normal in _triangles(expanded, remapped, texcoords):
        plane = tuple(np.round(normal, 4))
        for point, uv in zip(points, uvs):
            key = (plane, tuple(np.round(point, 6)))
            if key in seen:
                assert uv == pytest.approx(seen[key])
            seen[key] = uv


@pytest.mark.parametrize('angle', [0, 90, 180, 270, 30])
def test_coplanar_octants_have_no_seam(angle, tmp_path):
    """The left and right octant that form one pyramid face show one continuous texture."""
    shared = {}
    for cls in (HippedRoofOctantLeft, HippedRoofOctantRight):
        roof = cls(anchor_point=(5.0, 5.0), size=(5, 5), height=2.5, orientation_angle=angle)
        expanded, remapped, texcoords = _uvs(roof, tmp_path)
        tri = remapped[0]  # the outer slope
        # Millimetre keys: each element gets a tiny unique v_anchor offset (z-fighting guard)
        shared[cls] = {tuple(np.round(expanded[i], 3)): np.array(texcoords[i]) for i in tri}
    left, right = shared.values()
    common = set(left) & set(right)
    assert len(common) == 2   # apex and eave midpoint
    for point in common:
        assert left[point] == pytest.approx(right[point], abs=1e-4)
