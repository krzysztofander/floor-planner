# Feature: fine-grained-textures-for-roofs

**Status:** Complete  
**Priority:** Medium  
**Estimated Effort:** 1.5 days

## Overview

Roof elements get the per-face `textures` parameter that box elements already have (see [fine-grained-textures-for-boxes.md](fine-grained-textures-for-boxes.md)). Each slope of a roof, the underside of the roof, and the edges of the roof shell can have their own:

- texture (or explicitly none),
- texture scale, either relative to the face size or in metres,
- diffuse colour, specular colour and shininess,
- opacity, and `double_sided`.

The entry format, the `.mtl` fallback, materials per face and variables in values all work as for boxes. What is new is the set of face names for roofs. The fixed 3 m texture tile of roofs becomes a class default, so roofs without `textures` look exactly as they do today.

Elements affected (7 registered types):

`gable_roof hipped_roof single_slope_roof hipped_roof_octant_left hipped_roof_octant_right hipped_internal_octant_left hipped_internal_octant_right`

Not affected:
- `half_gable_end` and `half_gable_end_glass` already accept `textures` with box-like faces.
- `greenhouse`, `glass_slope` and the other non-box elements keep their `.mtl`.

## Motivation

Today a roof has one look per element type: every face of every roof of that type gets the type's `.mtl` (for `gable_roof`, roof tiles) with a fixed 3 m tile. Real roofs are not like that:

- **Underside.** A roof is exported as a shell (outer surface, underside, closing strips). The underside of a cathedral ceiling (e.g. the `salony_katedralne` variant of `dom_projekt`) shows roof tiles from inside instead of plaster or wooden boards.
- **One slope.** Solar panels, a skylight band or a green roof cover one slope, not the whole roof.
- **Edges.** Eaves and verges are often a different colour (fascia boards, flashing).

## Decisions (from review)

| # | Topic | Decision |
|---|-------|----------|
| 1 | Per-slope faces | Yes: every slope of a roof is a separate face. |
| 2 | Octants | Octants (external and internal) have one slope, named `slope`. |
| 3 | Gable roof slopes | Always `slope_side_a` and `slope_side_b`, whatever the ridge direction. The docs describe which one is front / back / left / right for each ridge direction and rotation. |
| 4 | Edges | One `edges` face for all closing strips of the shell. |
| 5 | Seam between coplanar octants | Fixed before this feature, as a separate change: the horizontal texture position on roofs is measured from a world-fixed origin, so coplanar pieces of different elements line up. |
| 6 | Hipped roof slopes | `slope_front`, `slope_back`, `slope_left`, `slope_right`, named by the direction they face in the local frame (hips included). |
| 7 | Single-slope roof | One slope, named `slope`, like the octants. |
| 8 | `slopes` group | Yes: all slope faces of the element, so the outer surface can be set at once while `underside` and `edges` differ. |
| 9 | `scale_relative` on roofs | Per plane, over the plane's upright bounding rectangle. Coplanar pieces of different elements are then not continuous; `scale_meters` is. |

## Current State (what the code does now)

| Topic | Today | Where |
|-------|-------|-------|
| Roof geometry | outer surface of the slopes, then `_add_roof_inner_surface()` adds the underside (outer shifted down by `roof_thickness`, reversed winding) and closing strips along every boundary edge | `*RoofGeometry3D`, `*OctantGeometry3D`, `_add_roof_inner_surface()` in [geometry_3d.py](../../floor_planner/geometry_3d.py) |
| Roof `face_groups` | inconsistent names, outer surface only: gable `front_slope`/`back_slope` or `left_slope`/`right_slope`; hipped `front_slope`, `back_slope`, `left_hip`, `right_hip` (or `left_slope`… / `front_hip`…), pyramid `front`/`right`/`back`/`left`; single slope and octants `slope`. Underside and strips are only in `all`. No code outside geometry_3d.py reads these names. | same |
| Roof UVs | upright on every face, image bottom on the lowest point of the plane, U from a world-fixed origin; distances divided by `element.texture_scale` | `_generate_downhill_uvs_expanded()` in [gltf_exporter.py](../../floor_planner/gltf_exporter.py), chosen by `_RoofBase._downhill_uvs` |
| Roof material | one material per element, from the type's `.mtl` | `_get_default_material()` |
| Roof tile size | fixed `texture_scale=3` passed by `_RoofBase.__init__`; not a YAML parameter | [roof.py](../../floor_planner/elements/foundation/roof.py) |
| `textures` support | validation and lookup hard-coded to the six box faces and the `sides` group (`BOX_FACES`, `SIDE_FACES`, `GROUP_KEYS`); `_init_face_textures()`, `get_face_textures()`, `get_default_face_textures()` live on `RectangularGeometry3D`, which roofs do not inherit | [face_textures.py](../../floor_planner/face_textures.py), [geometry_3d.py](../../floor_planner/geometry_3d.py) |

## Design

### Face names

Faces are named in the roof's own frame, i.e. as it is with `orientation_angle = 0` and before placement. Local X is the first value of `size`, local Z the second; in the 2D plan (angle 0) local +X points right and local +Z points up (+y of the plan).

**Faces common to all roofs**

| Face | Part of the shell |
|------|-------------------|
| `underside` | the inner surface (the ceiling seen from inside), under all slopes |
| `edges` | the closing strips between outer surface and underside, along every open edge of the shell (eaves, verges, the high edge of a single-slope roof, the cut edges of octants) |

**Slopes per roof type**

| Roof | Slope faces |
|------|-------------|
| `gable_roof` | `slope_side_a`, `slope_side_b` |
| `hipped_roof` | `slope_front`, `slope_back`, `slope_left`, `slope_right` |
| `single_slope_roof` | `slope` |
| `hipped_roof_octant_left/right`, `hipped_internal_octant_left/right` | `slope` |

Group:
- `slopes` = all slope faces of the element (the outer surface, i.e. what is seen from above);
- `default` = all faces.

Validation knows the faces of each roof type. A face name the type does not have (e.g. `slope_front` on a `gable_roof`, `slope_side_a` on an octant) is an error. Roofs have no extra faces, so `extras` is not allowed for them.

**Gable roof: which slope is side a / side b**

The sides follow the existing `extension_a` / `extension_b` parameters: `slope_side_a` is the slope that `extension_a` extends, `slope_side_b` the one `extension_b` extends.

| Ridge | When | `slope_side_a` | `slope_side_b` |
|-------|------|----------------|----------------|
| along local X | `orientation_angle` is set (any value), or `x_size >= z_size` | slope at local z = 0, faces −Z | slope at local z = z_size, faces +Z |
| along local Z | `orientation_angle` not set and `x_size < z_size` | slope at local x = 0, faces −X | slope at local x = x_size, faces +X |

With the ridge along local X, the direction each slope faces in the 2D plan for the usual rotations:

| `orientation_angle` | `slope_side_a` faces | `slope_side_b` faces |
|---------------------|----------------------|----------------------|
| 0 | down (−y): the front slope | up (+y): the back slope |
| 90 | right (+x) | left (−x) |
| 180 | up (+y) | down (−y) |
| 270 | left (−x) | right (+x) |

In general `slope_side_a` faces the plan direction `orientation_angle − 90°` (measured counter-clockwise from +x), `slope_side_b` the opposite one. With the ridge along local Z (no `orientation_angle`), `slope_side_a` faces left (−x) and `slope_side_b` right (+x).

**Hipped roof: slope names**

Slopes are named by the direction they face in the local frame, like box sides: `slope_front` faces −Z (the z = 0 edge, lower edge of the plan at angle 0), `slope_back` +Z, `slope_left` −X, `slope_right` +X. This holds for all three shapes:

| Shape | `slope_front` / `slope_back` | `slope_left` / `slope_right` |
|-------|------------------------------|------------------------------|
| `x_size > z_size` (ridge along X) | trapezoids | hip triangles |
| `x_size < z_size` (ridge along Z) | hip triangles | trapezoids |
| square (pyramid) | triangles | triangles |

The faces rotate with the element: at `orientation_angle` θ a slope that faces local direction d faces plan direction d + θ.

### YAML

```yaml
- type: gable_roof
  anchor_point: [1, 44]
  size: [10, 6]
  height: 3.0
  orientation_angle: 0
  textures:
    slope_side_b:                       # back slope: solar panels
      texture: special/solar_panels.jpg
      scale_meters: 1.0
    underside:                          # cathedral ceiling
      texture: wood/pine_boards.jpg
      scale_meters: 0.5
    edges:
      texture: null
      diffuse: [0.2, 0.2, 0.2]

- type: hipped_roof_octant_left
  anchor_point: [20, 20]
  size: [5, 5]
  textures:
    slope:     {diffuse: [0.6, 0.3, 0.2]}
    underside: {texture: surface/white-grayish-plain.jpg, scale_relative: 1.0}
```

Keys of `textures` for roofs: `default`, `slopes`, the slope faces of the type, `underside`, `edges`. Keys of each entry are the same as for boxes: `texture`, `scale_relative`, `scale_meters`, `diffuse`, `specular`, `shininess`, `opacity`, `double_sided`. Validation and variable resolution are the same as for boxes.

### Resolution rules (per face, per property)

```
slope face:            face entry  →  slopes  →  default  →  class default  →  .mtl  →  built-in
underside / edges:     face entry  →             default  →  class default  →  .mtl  →  built-in
```

The class default of every roof (on `_RoofBase`) is

```python
_default_textures = {'default': {'scale_meters': 3.0}}
```

which replaces the fixed `texture_scale=3`. A roof without `textures` therefore keeps its 3 m tiles and its `.mtl` look.

### UVs (per face)

The orientation stays as it is now: on every face the image is upright, its bottom edge on the lowest point of the plane, not mirrored when seen from outside; horizontal faces use world +Z as "up". Each face is projected per plane (a slope is one plane; `underside` and `edges` consist of several planes).

| Scale | U | V |
|-------|---|---|
| `scale_meters: m` | world-anchored horizontal position / m (coplanar pieces line up, as now) | 1 − height above the lowest point of the plane, along the slope / m |
| none (stretched) / `scale_relative: r` | (position − left edge of the plane) / plane width × r | 1 − (height above the lowest point of the plane) / plane height × r |

Width and height are those of the plane's bounding rectangle in its upright frame. With `scale_relative` each plane is stretched on its own, so coplanar pieces of different elements are not continuous.

### Technical changes

**Face schemas ([face_textures.py](../../floor_planner/face_textures.py))**
- New `FaceSchema` (frozen dataclass): `faces: tuple[str, ...]`, `groups: dict[str, tuple[str, ...]]` (group name → member faces), `allow_extras: bool`.
- `BOX_SCHEMA = FaceSchema(BOX_FACES, {'sides': SIDE_FACES}, allow_extras=True)` — today's behaviour.
- `FaceTextures.from_yaml(data, where, schema=BOX_SCHEMA)`: allowed keys = `default`, the schema's groups, its faces and (if allowed) `extras`. Group entries are stored in a dict (`groups`); `sides` remains available for boxes.
- `FaceTextures.chain(name)`: face entry → the entries of the groups that contain the face (schema order) → `default`; extra faces as today.
- Error messages list the faces of the element type.

**Shared mixin**
- Move `_default_textures`, `_extra_faces`, `_init_face_textures()`, `get_face_textures()` and `get_default_face_textures()` from `RectangularGeometry3D` into a `FaceTexturesMixin` with a class attribute `_face_schema` (default `BOX_SCHEMA`). `RectangularGeometry3D` inherits it, so boxes are unchanged. `get_default_face_textures()` validates the class default with the class's schema (cached per class, as now).

**Roof geometry ([geometry_3d.py](../../floor_planner/geometry_3d.py))**
- Rename the outer-surface `face_groups` to the face names above:
  - `GableRoofGeometry3D`: `slope_side_a`, `slope_side_b` (both ridge directions);
  - `HippedRoofGeometry3D`: `slope_front`, `slope_back`, `slope_left`, `slope_right` (all three shapes);
  - `SingleSlopeRoofGeometry3D`, both octant geometries: `slope`.
- `_add_roof_inner_surface()` adds `underside` (the reversed copy of every outer triangle) and `edges` (the closing strips), and `slopes` (all outer triangles). `all` stays.
- Every triangle belongs to exactly one face.

**Roof elements ([roof.py](../../floor_planner/elements/foundation/roof.py))**
- `_RoofBase` inherits `FaceTexturesMixin`, sets `_default_textures` (above), and no longer passes `texture_scale=3`.
- `_RoofBase.__init__` and the five roof constructors (`GableRoof`, `HippedRoof`, `SingleSlopeRoof`, `_HippedRoofOctantBase`, `_HippedInternalOctantBase`) get `textures: dict | None = None` and pass it on; docstrings get `:param textures:`.
- `_face_schema` per class:
  - `GableRoof`: faces `slope_side_a`, `slope_side_b`, `underside`, `edges`; group `slopes`;
  - `HippedRoof`: `slope_front`, `slope_back`, `slope_left`, `slope_right`, `underside`, `edges`; group `slopes`;
  - `SingleSlopeRoof` and the octant bases: `slope`, `underside`, `edges`; group `slopes`.
  - No extras.

**glTF export ([gltf_exporter.py](../../floor_planner/gltf_exporter.py))**
- `_add_procedural_element()`: roofs (`_downhill_uvs`) resolve their faces like boxes (`face_names` from the element's schema, present in `face_groups`) and get one primitive per material group, using the existing grouping code.
- `_generate_downhill_uvs_expanded(element, vertices, indices, face_groups, resolved_faces)`: the scale per triangle comes from the resolved face it belongs to (formulas above) instead of `element.texture_scale`. It keeps one output triangle per input triangle, so `face_groups` indices stay valid for the material assignment.

**Variables:** no change; `_resolve_textures_param()` already resolves any face names.

**Docs**
- [element-parameters-reference.md](../element-parameters-reference.md): `textures` in the common roof parameters; the face names, the gable side table and the hipped naming; a roof subsection under "textures (Per-Face Textures)".
- [texture-tiling-guide.md](../texture-tiling-guide.md): roofs use `scale_meters` / `scale_relative`; the class default of 3 m.
- [texture-material-system.md](../texture-material-system.md): roofs resolve per face.
- [fine-grained-textures-for-boxes.md](fine-grained-textures-for-boxes.md): one line under "Not affected" pointing to this feature.

## Implementation Plan

### Phase 1: Face schemas (no change in behaviour)
- [x] `FaceSchema`, `BOX_SCHEMA`; `FaceTextures.from_yaml(..., schema)`, group dict, `chain()` over the schema's groups
- [x] `FaceTexturesMixin` with `_face_schema`; `RectangularGeometry3D` uses it
- [x] Box behaviour unchanged: the existing tests and golden checks pass without updates

### Phase 2: Roof geometry face groups
- [x] Rename the outer-surface groups in the five roof geometries
- [x] `_add_roof_inner_surface()` adds `underside`, `edges`, `slopes`
- [x] Unit tests: every triangle in exactly one face; slope names match the facing direction for both gable ridge directions, all hipped shapes, several `orientation_angle` values

### Phase 3: Roof elements and export
- [x] `_RoofBase`: mixin, `_default_textures`, drop `texture_scale=3`; `textures` on the five roof constructors; `_face_schema` per class
- [x] Exporter: per-face resolution and primitives for roofs; per-face scale in `_generate_downhill_uvs_expanded()`
- [x] Unit tests: validation (unknown face per type, `extras` rejected), resolution order (`slope_side_a` → `slopes` → `default`), per-face primitives and materials, `scale_meters` / `scale_relative` UV ranges

### Phase 4: Integration & docs
- [x] `examples/roofs/roofs_demo.yml`: a section with per-slope textures (gable side a/b, a hipped roof with one different slope), a textured underside and edges; the 2D golden image gains the two new roof outlines and a caption (textures themselves are 3D only)
- [x] Docs listed above

## Implementation Notes

Details settled during implementation:

- **Eave extensions do not move the texture** (changed after completion). The image bottom sits on the plane's lowest point, but not below the roof's base level (`v_anchor + roof_thickness` for `slopes`, `v_anchor` for `underside` / `edges`). An extension drops the eave below that level and the texture simply continues there, so an extended and a non-extended roof side by side are aligned. Roofs without extensions are unchanged; extended ones change in their UVs only.
- **Pyramid winding fixed.** A square `hipped_roof` (pyramid) had its slope triangles wound so their normals pointed down into the roof: from above, the visible surface was the copy that is now `underside`. The pyramid now winds like the elongated hipped roof (normals up and out). A unit test checks for every roof type that `slopes` face up and `underside` faces down. None of the example scenes or the `rzuty` plans has a pyramid, so their output is unchanged.
- **Old face group names removed.** `front_slope`, `left_hip`, `hips`, … are gone; nothing outside `geometry_3d.py` used them. `slopes` and `all` keep their meaning (now `slopes` = all outer triangles of every roof type).
- **`scale_relative` extents** are taken per face and plane, so `edges` strips that happen to be coplanar are stretched together.
- **No-spec regression:** the glTF of `examples/roofs/roofs_demo.yml` and of `dom_projekt3` / `dom_projekt4_salon_katerdalny` (from scratch copies) is identical before and after (`compare_summaries`: 0 differences). Roofs without `textures` still produce one primitive with the `<type>_material` material.
- **Primitive order:** with several looks, primitives follow the triangle order (first slope first), so material names like `hipped_roof_material_1` can come before `hipped_roof_material`.

## Testing Strategy

1. **Unit tests** (pytest, `tests/unit/`): see the phases above.
2. **No-spec regression (must be identical).** Without `textures`, the glTF of every project must not change: materials, primitive counts, POSITION and TEXCOORD_0 values. Compare `gltf_summary()` (from `tests/scenes/gltf_checks.py`) before and after for `examples/roofs/roofs_demo.yml` and for the roof plans of `rzuty` (`dom_projekt3`, `dom_projekt4_salon_katerdalny`), run from copies in the scratchpad; `rzuty` itself is never written.
3. **`make check`** passes; 2D golden images unchanged.
4. **Visual check** in the 3D viewer: the demo section, slope names at several rotations, underside seen from inside.

## Open Questions

None. All decisions are recorded in the Decisions table.

## References

- [fine-grained-textures-for-boxes.md](fine-grained-textures-for-boxes.md) – the box feature this extends
- [texture-tiling-guide.md](../texture-tiling-guide.md) – roof UV orientation
- `_add_roof_inner_surface`, roof geometries – [geometry_3d.py](../../floor_planner/geometry_3d.py)
- `_generate_downhill_uvs_expanded`, `_add_procedural_element`, `_resolve_element_faces` – [gltf_exporter.py](../../floor_planner/gltf_exporter.py)
- `FaceTextures`, `resolve_face` – [face_textures.py](../../floor_planner/face_textures.py)
