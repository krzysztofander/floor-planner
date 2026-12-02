"""Unit tests: face schemas of the ``textures`` structure (floor_planner/face_textures.py)."""

import pytest

from floor_planner.elements import Wall
from floor_planner.face_textures import (BOX_SCHEMA, FaceSchema, FaceSpec, FaceTextures, FaceTexturesMixin,
                                         resolve_face)

# A roof-like schema: slope faces with a group, two faces outside the group, no extras
ROOF_LIKE = FaceSchema(('slope_a', 'slope_b', 'underside', 'edges'),
                       (('slopes', ('slope_a', 'slope_b')),))


def _resolve(name, textures):
    return resolve_face(name, textures, FaceTextures(schema=textures.schema), {}, lambda ref, source: ref)


# ── Box schema: unchanged behaviour ───────────────────────────────────────────

def test_box_chain_face_sides_default():
    textures = FaceTextures.from_yaml({'default': {'shininess': 1}, 'sides': {'shininess': 2},
                                       'front': {'shininess': 3}})
    assert [spec.shininess for spec in textures.chain('front')] == [3, 2, 1]
    assert [spec.shininess for spec in textures.chain('top')][-1] == 1
    assert len(textures.chain('top')) == 2           # top is not in 'sides'
    assert textures.sides.shininess == 2


def test_box_extras():
    textures = FaceTextures.from_yaml({'extras': {'inside_left': {'shininess': 5}}, 'default': {'shininess': 1}})
    assert [spec.shininess for spec in textures.chain('inside_left')] == [5, 1]


@pytest.mark.parametrize('data', [
    {'roof': {}},                                    # unknown face
    {'extras': {'sides': {}}},                       # reserved extra name
    {'extras': {'front': {}}},
    {'extras': {'default': {}}},
])
def test_box_validation_errors(data):
    with pytest.raises(ValueError):
        FaceTextures.from_yaml(data)


def test_wall_uses_box_schema():
    wall = Wall(anchor_point=(0, 0), length=2, thickness=0.2, textures={'sides': {'shininess': 7}})
    assert isinstance(wall, FaceTexturesMixin)
    assert wall._face_schema is BOX_SCHEMA
    assert wall.get_face_textures().sides.shininess == 7
    assert Wall.get_default_face_textures().is_empty()


# ── Other schemas ──────────────────────────────────────────────────────────────

def test_custom_schema_chain():
    textures = FaceTextures.from_yaml({'default': {'shininess': 1}, 'slopes': {'shininess': 2},
                                       'slope_b': {'shininess': 3}}, schema=ROOF_LIKE)
    assert _resolve('slope_b', textures).shininess == 3
    assert _resolve('slope_a', textures).shininess == 2
    assert _resolve('underside', textures).shininess == 1   # not in 'slopes'
    assert [spec.shininess for spec in textures.chain('slope_a')] == [FaceSpec().shininess, 2, 1]


@pytest.mark.parametrize('data', [
    {'front': {}},                                   # a box face, not in this schema
    {'sides': {}},                                   # a box group, not in this schema
    {'extras': {'x': {}}},                           # extras not allowed
])
def test_custom_schema_validation_errors(data):
    with pytest.raises(ValueError):
        FaceTextures.from_yaml(data, schema=ROOF_LIKE)


def test_schema_definition_errors():
    with pytest.raises(ValueError):
        FaceSchema(('a', 'a'))                       # duplicate face
    with pytest.raises(ValueError):
        FaceSchema(('a', 'default'))                 # reserved name
    with pytest.raises(ValueError):
        FaceSchema(('a',), (('g', ('b',)),))         # group with an unknown face


def test_mixin_uses_class_schema():
    class Element(FaceTexturesMixin):
        _face_schema = ROOF_LIKE
        _default_textures = {'slopes': {'scale_meters': 3.0}}

    element = Element()
    element._init_face_textures({'underside': {'texture': None}})
    assert element.get_face_textures().schema is ROOF_LIKE
    assert Element.get_default_face_textures().groups['slopes'].scale_meters == 3.0
    with pytest.raises(ValueError):
        element._init_face_textures({'top': {}})
