"""Unit tests: half gable end walls (floor_planner/elements/foundation/roof.py, HalfGableEndGeometry3D)."""

import math

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pytest

from floor_planner.elements import HalfGableEnd, HalfGableEndGlass
from floor_planner.elements.registry import create_elements_registry
from floor_planner.gltf_exporter import GLTFExporter


def _signed_volume(vertices, indices):
    """Volume enclosed by the mesh; positive when all normals point outwards."""
    volume = 0.0
    for a, b, c in indices:
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = vertices[a], vertices[b], vertices[c]
        volume += (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6
    return volume


def _make(cls=HalfGableEnd, **kwargs):
    params = dict(anchor_point=(1.0, 2.0), length=3.0, thickness=0.2, height=1.5, v_anchor=2.7)
    params.update(kwargs)
    return cls(**params)


def test_registered_types():
    registry = create_elements_registry()
    assert registry['half_gable_end'] is HalfGableEnd
    assert registry['half_gable_end_glass'] is HalfGableEndGlass
    for old in ('gable_end_wall_left', 'gable_end_wall_right', 'gable_end_glass_left', 'gable_end_glass_right'):
        assert old not in registry


@pytest.mark.parametrize('cls', [HalfGableEnd, HalfGableEndGlass])
def test_defaults(cls):
    element = cls(anchor_point=(0, 0), length=3.0, thickness=0.2)
    assert element.orientation_angle == 0
    assert element.color == 'grey'
    assert element.get_layer() == 'roof'
    # Same vertical defaults as GableRoof: base at the wall plate, 2.5 m rise
    assert element.v_anchor == pytest.approx(2.70, abs=1e-3)
    assert element.height == pytest.approx(2.5)


@pytest.mark.parametrize('angle', [0, 90, 180, 270, 33])
def test_closed_prism_with_outward_normals(angle):
    element = _make(orientation_angle=angle)
    vertices, indices, face_groups = element.generate_vertices_and_indices()
    expected = 0.5 * element.length * element.height * element.thickness
    assert _signed_volume(vertices, indices) == pytest.approx(expected, rel=1e-6)
    assert set(face_groups) == {'front', 'back', 'right', 'bottom', 'top'}
    assert sorted(t for tris in face_groups.values() for t in tris) == list(range(len(indices)))


@pytest.mark.parametrize('angle', [0, 90, 180, 270])
@pytest.mark.parametrize('length, thickness', [(-3.0, 0.2), (3.0, -0.2), (-3.0, -0.2)])
def test_negative_dimensions_keep_outward_normals(angle, length, thickness):
    """A negative length / thickness (e.g. from a YAML expression) mirrors the
    prism but must not turn it inside out (inward faces get culled in 3D)."""
    element = _make(orientation_angle=angle, length=length, thickness=thickness)
    vertices, indices, _ = element.generate_vertices_and_indices()
    expected = 0.5 * abs(length) * element.height * abs(thickness)
    assert _signed_volume(vertices, indices) == pytest.approx(expected, rel=1e-6)


def test_profile_rises_from_anchor_to_ridge():
    element = _make()
    y0 = element.v_anchor
    vertices, _, _ = element.generate_vertices_and_indices()
    # Anchor end (x = 1): only at base level; far end (x = 4): up to the full height
    at_anchor = {round(y, 6) for x, y, _ in vertices if abs(x - 1.0) < 1e-9}
    at_ridge = {round(y, 6) for x, y, _ in vertices if abs(x - 4.0) < 1e-9}
    assert at_anchor == {round(y0, 6)}
    assert at_ridge == {round(y0, 6), round(y0 + 1.5, 6)}
    # Thickness along +y of the plan (local z)
    assert {round(z, 6) for _, _, z in vertices} == {2.0, 2.2}


def test_two_halves_close_a_gable_end():
    """Two halves on opposite slopes (one rotated by 180°) meet under the ridge."""
    left = _make(anchor_point=(0.0, 0.0), orientation_angle=0)
    right = _make(anchor_point=(6.0, 0.2), orientation_angle=180)

    def ridge_points(element):
        # Each element gets a tiny unique v_anchor offset (z-fighting guard), so use its own top
        top = element.v_anchor + element.height
        vertices, _, _ = element.generate_vertices_and_indices()
        return {(round(x, 6), round(z, 6)) for x, y, z in vertices if abs(y - top) < 1e-9}

    assert ridge_points(left) == ridge_points(right) == {(3.0, 0.0), (3.0, 0.2)}


def test_draws_dashed_hollow_rectangle():
    fig, ax = plt.subplots()
    try:
        _make(orientation_angle=90).draw(ax)
        (patch,) = ax.patches
        assert not patch.get_fill()
        assert patch.get_linestyle() == '--'
        assert matplotlib.colors.same_color(patch.get_edgecolor(), 'grey')
        assert patch.get_width() == pytest.approx(3.0)
        assert patch.get_height() == pytest.approx(0.2)
        assert patch.get_angle() == pytest.approx(90)
    finally:
        plt.close(fig)


def test_export_uses_type_material(tmp_path):
    exporter = GLTFExporter(tmp_path)
    exporter.add_element(_make(cls=HalfGableEndGlass))
    names = [m['name'] for m in exporter.materials]
    assert names == ['half_gable_end_glass_material']
    assert exporter.materials[0].get('alphaMode') == 'BLEND'


def test_export_per_face_textures(tmp_path):
    exporter = GLTFExporter(tmp_path)
    element = _make(textures={'top': {'diffuse': [1.0, 0.0, 0.0]}})
    exporter.add_element(element)
    (mesh,) = exporter.meshes
    assert len(mesh['primitives']) == 2
    assert len({p['material'] for p in mesh['primitives']}) == 2


def test_sloped_face_uvs_follow_the_slope(tmp_path):
    exporter = GLTFExporter(tmp_path)
    element = _make(textures={'top': {'scale_meters': 1.0}})
    vertices, indices, face_groups = element.generate_vertices_and_indices()
    resolved = exporter._resolve_element_faces(element, ['top', 'default'])
    texcoords = exporter._generate_planar_face_uvs(element, vertices, indices, face_groups, resolved)
    top_vertices = {i for tri in face_groups['top'] for i in indices[tri]}
    u_max = max(texcoords[i][0] for i in top_vertices)
    v_max = max(texcoords[i][1] for i in top_vertices)
    assert u_max == pytest.approx(0.2)                     # across the thickness
    assert v_max == pytest.approx(math.hypot(3.0, 1.5))    # true length of the slope
