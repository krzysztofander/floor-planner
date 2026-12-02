"""Unit tests: ``inner_height`` - the rise of the roof underside (_RoofShellGeometry3D)."""

import numpy as np
import pytest

from floor_planner.elements import (GableRoof, HippedRoof, SingleSlopeRoof, HippedRoofOctantLeft,
                                    HippedRoofOctantRight, HippedInternalOctantLeft, HippedInternalOctantRight)
from floor_planner.gltf_exporter import GLTFExporter
from floor_planner.variables import resolve_element_params

ROOFS = [
    (GableRoof, {'size': (10, 6), 'orientation_angle': 0}),
    (GableRoof, {'size': (6, 10)}),
    (GableRoof, {'size': (10, 6), 'orientation_angle': 30, 'extension_a': 0.8, 'extension_b': 0.3}),
    (GableRoof, {'size': (6, 10), 'extension_a': 0.3}),
    (GableRoof, {'size': (6, 10), 'extension_b': 0.6}),
    (HippedRoof, {'size': (10, 6), 'orientation_angle': 30}),
    (HippedRoof, {'size': (6, 6)}),
    (SingleSlopeRoof, {'size': (8, 6), 'orientation_angle': 200, 'extension': 0.5}),
    (HippedRoofOctantLeft, {'size': (5, 5), 'orientation_angle': 90, 'extension': 0.4}),
    (HippedRoofOctantRight, {'size': (5, 5)}),
    (HippedRoofOctantRight, {'size': (3, 5), 'orientation_angle': 270, 'extension': 0.7}),
    (HippedInternalOctantLeft, {'size': (5, 5), 'orientation_angle': 180}),
    (HippedInternalOctantLeft, {'size': (4, 5), 'orientation_angle': 30, 'extension': 0.5}),
    (HippedInternalOctantRight, {'size': (5, 5), 'extension': 0.4}),
]
HEIGHT, THICKNESS = 3.0, 0.3
EXTENSIONS = ('extension', 'extension_a', 'extension_b')
INTERNAL = (HippedInternalOctantLeft, HippedInternalOctantRight)


def _shell(cls, kwargs, **extra):
    roof = cls(anchor_point=(2.0, 1.0), height=HEIGHT, roof_thickness=THICKNESS, **kwargs, **extra)
    vertices, indices, face_groups = roof.generate_vertices_and_indices()
    # Heights from the roof's own v_anchor (each element gets a tiny unique offset: z-fighting guard)
    vertices = np.array(vertices) - [0, roof.v_anchor, 0]
    n = len(vertices) // 2          # outer surface first, then the underside (same order)
    return roof, vertices[:n], vertices[n:], indices, face_groups


@pytest.mark.parametrize('cls, kwargs', ROOFS)
def test_default_underside_is_parallel(cls, kwargs):
    roof, outer, inner, *_ = _shell(cls, kwargs)
    assert roof.inner_height is None
    assert inner == pytest.approx(outer - [0, THICKNESS, 0])


@pytest.mark.parametrize('cls, kwargs', ROOFS)
def test_inner_height_equal_to_height_changes_nothing(cls, kwargs):
    default = _shell(cls, kwargs)
    same = _shell(cls, kwargs, inner_height=HEIGHT)
    assert same[1] == pytest.approx(default[1]) and same[2] == pytest.approx(default[2])
    assert same[3] == default[3] and same[4] == default[4]


def _height_on(points, indices, triangles, plan):
    """Height of the surface (``triangles`` of ``points``) above the plan point, None when outside."""
    for tri in triangles:
        a, b, c = (points[i][[0, 2]] for i in indices[tri])
        m = np.array([b - a, c - a]).T
        if abs(np.linalg.det(m)) < 1e-12:
            continue
        u, v = np.linalg.solve(m, plan - a)
        if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9:
            ya, yb, yc = (points[i][1] for i in indices[tri])
            return ya + u * (yb - ya) + v * (yc - ya)
    return None


@pytest.mark.parametrize('cls, kwargs', ROOFS)
def test_without_extension_no_extra_vertices(cls, kwargs):
    plain = {k: v for k, v in kwargs.items() if k not in EXTENSIONS}
    default = _shell(cls, plain)
    bent = _shell(cls, plain, inner_height=1.2)
    assert len(bent[1]) == len(default[1]) and bent[3] == default[3] and bent[4] == default[4]


@pytest.mark.parametrize('cls, kwargs', ROOFS)
@pytest.mark.parametrize('inner_height', [1.2, 0.0, -0.5, 4.0])
def test_underside_rises_inner_height_and_bends_at_the_eave(cls, kwargs, inner_height):
    """Inside the footprint the underside rises inner_height from the low line at
    v_anchor; in the overhang it is parallel to the outer surface."""
    _, outer_default, _, indices_default, groups_default = _shell(cls, kwargs)
    plain = {k: v for k, v in kwargs.items() if k not in EXTENSIONS}
    _, outer_plain, _, indices_plain, groups_plain = _shell(cls, plain)
    _, outer, inner, indices, groups = _shell(cls, kwargs, inner_height=inner_height)
    # The outer surface is the same: every outer vertex lies on the default outer surface
    for point in outer:
        assert _height_on(outer_default, indices_default, groups_default['slopes'], point[[0, 2]]) == \
            pytest.approx(point[1], abs=1e-9)
    assert inner[:, [0, 2]] == pytest.approx(outer[:, [0, 2]])
    # Vertical thickness at the bend (eave line of the footprint)
    drop = THICKNESS + (HEIGHT - inner_height if cls in INTERNAL else 0)
    for point, below in zip(outer, inner):
        on_plain = _height_on(outer_plain, indices_plain, groups_plain['slopes'], point[[0, 2]])
        if on_plain is not None:     # inside the footprint: the plain underside scaled about v_anchor
            assert below[1] == pytest.approx((on_plain - THICKNESS) * inner_height / HEIGHT, abs=1e-9)
        else:                        # overhang: parallel to the outer surface
            assert below[1] == pytest.approx(point[1] - drop, abs=1e-9)


@pytest.mark.parametrize('cls, kwargs', ROOFS)
def test_underside_faces_down_for_any_inner_height(cls, kwargs):
    for inner_height in (1.2, 0.0, -0.5, 4.0):
        _, outer, inner, indices, groups = _shell(cls, kwargs, inner_height=inner_height)
        vertices = np.vstack([outer, inner])
        for tri in groups['underside']:
            a, b, c = vertices[list(indices[tri])]
            assert np.cross(b - a, c - a)[1] < 0


def test_scissor_gable():
    roof, outer, inner, *_ = _shell(GableRoof, {'size': (10, 6), 'orientation_angle': 0}, inner_height=1.5)
    v = 0.0   # heights from v_anchor
    ridge = np.isclose(outer[:, 2], 1.0 + 3.0)        # plan z = anchor z + half span
    eave = ~ridge
    assert outer[ridge, 1] == pytest.approx(v + HEIGHT + THICKNESS)
    assert inner[ridge, 1] == pytest.approx(v + 1.5)
    assert inner[eave, 1] == pytest.approx(v)
    assert (outer - inner)[eave, 1] == pytest.approx(THICKNESS)
    # Thickness at the ridge: height + roof_thickness - inner_height
    assert (outer - inner)[ridge, 1] == pytest.approx(HEIGHT + THICKNESS - 1.5)


def test_overhang_underside_parallel_to_the_roof():
    ext = 0.6
    _, outer, inner, *_ = _shell(SingleSlopeRoof, {'size': (8, 6), 'orientation_angle': 0, 'extension': ext},
                                 inner_height=1.5)
    low = np.isclose(outer[:, 2], 1.0 - ext)          # extended eave
    bend = np.isclose(outer[:, 2], 1.0)               # footprint eave
    assert low.sum() == 2 and bend.sum() == 2
    assert outer[low, 1] == pytest.approx(THICKNESS - ext * HEIGHT / 6)
    assert inner[low, 1] == pytest.approx(-ext * HEIGHT / 6)      # roof slope, roof_thickness below
    assert inner[bend, 1] == pytest.approx(0.0)


def test_internal_octant_overhang_hangs_from_the_underside_eave():
    ext = 0.5
    _, outer, inner, *_ = _shell(HippedInternalOctantRight, {'size': (5, 5), 'extension': ext}, inner_height=1.2)
    eave = np.isclose(outer[:, 2], 1.0 + 5 + ext)
    bend = np.isclose(outer[:, 2], 1.0 + 5)
    assert eave.sum() == 2 and bend.sum() == 2
    assert inner[bend, 1] == pytest.approx(1.2)
    assert inner[eave, 1] == pytest.approx(1.2 + ext * HEIGHT / 5)


@pytest.mark.parametrize('cls, kwargs', [(GableRoof, {'size': (10, 6), 'orientation_angle': 0, 'extension_a': 0.8}),
                                         (SingleSlopeRoof, {'size': (8, 6), 'extension': 0.6}),
                                         (HippedRoofOctantLeft, {'size': (4, 5), 'extension': 0.5})])
def test_underside_texture_continuous_across_the_bend(cls, kwargs, tmp_path):
    roof = cls(anchor_point=(2.0, 1.0), height=HEIGHT, roof_thickness=THICKNESS, inner_height=1.2, **kwargs)
    vertices, indices, face_groups = roof.generate_vertices_and_indices()
    exporter = GLTFExporter(tmp_path)
    resolved = exporter._resolve_element_faces(roof, [*roof._face_schema.faces, 'default'])
    expanded, remapped, texcoords = exporter._generate_downhill_uvs_expanded(
        roof, vertices, indices, face_groups, resolved)
    seen = {}
    for tri in face_groups['underside']:
        for i in remapped[tri]:
            seen.setdefault(tuple(np.round(expanded[i], 6)), []).append(np.array(texcoords[i]))
    # The bend (eave line of the footprint) is the underside's line at v_anchor
    bend = [uvs for point, uvs in seen.items() if abs(point[1] - roof.v_anchor) < 1e-6 and len(uvs) > 1]
    assert bend
    for uvs in bend:
        for uv in uvs[1:]:
            assert uv == pytest.approx(uvs[0], abs=1e-9)


def test_inner_height_accepts_variables():
    params = resolve_element_params({'inner_height': 'h - 1'}, {'h': 3.5})
    assert params['inner_height'] == pytest.approx(2.5)
