# Feature: Roof Areas

**Status:** Complete
**Priority:** Medium
**Estimated Effort:** 1 day

## Overview

Roof elements get an area summary like the one rooms have: a footprint area, a slope
(surface) area and the roof angle, computed from the roof's own geometry. The numbers can
be printed on the drawing (`options.Roof.area`) and listed, per `purpose`, in a separate
column of the floor plan `report` (`roof_areas`), with a total slope area and the footprint
area for each angle in use.

## Motivation

A room's inner area is computed once from its walls, shown on the plan and added up in the
report by `purpose`. Roofs are the other surface one has to size and price (sheets, tiles,
insulation, gutters), and today their areas have to be worked out by hand from `size`,
`height` and the extensions. For a sloped surface two numbers matter: the footprint (what
the plan shows) and the true slope area; they are tied by the angle:

```text
footprint = slope_area × cos(angle)
```

For a roof made of several pieces (gable wings, octants of a hipped corner) the report should
add them up, and because material cost depends on the pitch, the footprint totals are wanted
per angle.

## Feasibility (summary)

**Feasible and local.** All seven roof element types share `_RoofBase`
([roof.py](../../floor_planner/elements/foundation/roof.py)) and build their 3D shape through
`_roof_surface(rise, bend)` in [geometry_3d.py](../../floor_planner/geometry_3d.py), which
returns the outer surface as triangles grouped per slope face (`slope`, `slope_side_a` /
`slope_side_b`, `slope_front` / `slope_back` / `slope_left` / `slope_right`). The surface
already includes the eave extensions (`extension`, `extension_a`, `extension_b`), so **one
computation serves every roof type**: the slope area is the sum of the triangle areas, the
footprint is the sum of their projections on the plan, and the angle follows from the two.
Nothing has to be derived by hand per type; the hand formulas become the tests.

The options family `Roof` already exists in [options.py](../../floor_planner/options.py)
(`_ROOF_TYPES`), so `options.Roof.area` reaches all roof types, and a single type can still
override it (`options.GableRoof.area`). The drawn report in
[floor_plan.py](../../floor_planner/floor_plan.py) `draw_report` walks labeled rooms grouped
by `purpose` and draws one column per group; the roof column reuses the same drawing code
after a small extraction.

Half gable ends (`half_gable_end`, `half_gable_end_glass`) are wall pieces, not roof
surfaces (they derive from `RectangularElement` and are not in `_ROOF_TYPES`); they are out of
scope.

## Design

### Numbers

For one roof element, from the outer surface at `height` (the shift by `roof_thickness` and
the `inner_height` underside do not change the surface, so they are ignored):

| Quantity | Definition |
|----------|------------|
| slope area `S` | sum over the triangles of the slope faces of their 3D area |
| footprint `F` | sum of the plan projections of the same triangles (drop the vertical coordinate); includes the overhangs of the extensions, like the dotted lines in 2D |
| angle `θ` | per slope face: `acos(F_face / S_face)`; the faces of one element may differ |

Per face the identity `F = S × cos θ` holds exactly. Checked on the current geometry
(prototype of the computation on real elements): **every roof type has one angle** for all
its faces, also a rectangular `hipped_roof` (its ridge is inset so that the hips have the
pitch of the long slopes: 41.2° on all four faces of a 10 × 8 roof with `height: 3.5`).
The computation still works per face and keeps a list of distinct angles (rounded to
0.1°), so a future roof type with mixed pitches would print them joined with `/` and split
its footprint over the angle totals; today the list always has one entry. A flat roof
(`height: 0`) gives `θ = 0°` and `S = F`.

Verified values (used again in the tests):

| Roof | F | S | θ |
|------|---|---|---|
| gable 10 × 6, height 3 | 60.00 | 84.85 | 45.0° |
| the same with `extension_a: 1` | 70.00 | 98.99 | 45.0° |
| the same rotated by 37° | 60.00 | 84.85 | 45.0° |
| single slope 8 × 6, height 2.5, `extension: 0.5` | 52.00 | 56.33 | 22.6° |
| hipped 10 × 10, height 3.5 | 100.00 | 122.07 | 35.0° |
| octant 2.5 × 2.5, height 1.75 (external or internal) | 3.12 | 3.81 | 35.0° |

Implementation: a method on `_RoofBase`, e.g. `roof_areas()` returning a small frozen
dataclass `RoofAreas(slope, footprint, angles, faces)` with `faces` = per face name
`(slope, footprint, angle)`. It calls `self._roof_surface(self.height, bend=False)` and
needs only `numpy` cross products.

### User-Facing Changes

**Drawing** (`default_options` / `options`):

```yaml
default_options:
  Roof:
    area: true          # every roof type; GableRoof: {area: false} overrides one type
```

With `area: true` every roof element (labeled or not, like a room's `inner_area`) gets a
two-line text at the point where its label is drawn (the centre of `size`, rotated with the
roof), same style as the room area (`TextBox`, font 14, gray, no frame), rotated like the
roof label:

```text
60.0m²/84.9m²
45.0°
```

Precision on the drawing: areas 0.1 m², angle 0.1°. When the roof has a `label`, the label
stays where it is and the area text goes one line below it, so they do not overlap.

**Report** (`report` key of a floor plan):

```yaml
report:
  anchor_point: [12, 8]
  areas: true           # rooms, as today
  roof_areas: true      # new: roof column(s)
  total_area: true      # totals for both
```

`roof_areas: true` adds, after the room columns, one column per roof `purpose` group with
the same layout as the room columns (header in bold, bullet rows, right-aligned values),
twice as wide because the rows are longer:

```text
Main roof areas:                          Other roof areas:
  • North wing:   60.00m²/84.85m² 45.0°     • Porch:   52.00m²/56.33m² 22.6°
  • Corner NE:     3.12m²/ 3.81m² 35.0°
                                          Total slope area: 56.33 m²
Total slope area: 88.67 m²                Footprint at 22.6°: 52.00 m²
Footprint at 45.0°: 60.00 m²
Footprint at 35.0°: 3.12 m²
```

- Only **labeled** roofs are listed, as for rooms.
- Row format: `{label}: {F:.2f}m²/{S:.2f}m² {θ:.1f}°` (angles joined with `/` when a roof
  has two). Precision in the report: areas 0.01 m², angle 0.1°.
- Totals per column (per `purpose` group, as the room total is), printed when `total_area`
  is true (same switch as for rooms): `Total slope area` and one `Footprint at <angle>` line
  per distinct angle, sorted by angle, each the sum of the footprints of the faces with that
  angle.
- Groups: the new `purpose` parameter on roof elements, same semantics as a room's: a free
  string; roofs without one go under `Other roof areas:`; groups keep declaration order.
- `roof_areas` is independent of `areas` (a sheet may show only roofs).

**New element parameter:** `purpose: str | None = None` on all roof types (`gable_roof`,
`hipped_roof`, `single_slope_roof`, the four octants). Not on half gable ends.

### Technical Changes

- [roof.py](../../floor_planner/elements/foundation/roof.py)
  - `_RoofBase.__init__`: `purpose` parameter, stored on the element.
  - `_RoofBase.roof_areas()` and `_RoofBase.footprint_centroid()` (or one method returning
    both) built on `_roof_surface`; a module-level `RoofAreas` dataclass. Cache the result
    (the geometry does not change after construction).
  - `_RoofBase.draw`: after the label, when `get_element_option(<class name>, 'area', False)`
    is true, draw the two-line text with the same `TextBox` call as `Room.draw` uses for
    `inner_area` (`font_size=14, color='gray', edgecolor='none'`), rotated by
    `orientation_angle`. Subclasses with their own `draw` (gable, single slope, octants)
    all call `super().draw(ax)` first, so one place is enough; check the internal octant,
    which draws its own outline.
  - Export `RoofBase` (or keep `_RoofBase` and add an `is_roof()` helper) so that
    `FloorPlan` can find the roofs without listing the seven classes.
- [floor_plan.py](../../floor_planner/floor_plan.py)
  - `draw_report(..., roof_areas: bool = False)`.
  - Extract the column drawing from the room loop into
    `_draw_area_column(x, y, title, rows, totals) -> None`, where `rows` is a list of
    `(text_left, text_right)` and `totals` a list of strings; the room loop and the new roof
    loop both call it, so the formatting (fonts, bold header, spacing, `row_width`) stays
    identical by construction.
  - The roof loop: labeled roofs from `self.elements`, grouped by `purpose`, rows and totals
    as above; `x += row_width` per group, continuing after the room columns.
- [runner.py](../../floor_planner/runner.py): pass `report_params.get('roof_areas', False)`.
- [options.py](../../floor_planner/options.py): nothing; the `Roof` family exists.
- Docs: roof section and floor plan `report` line in
  [element-parameters-reference.md](../element-parameters-reference.md), README feature list,
  this document.

### Example

```yaml
default_options:
  Roof:
    area: true

floor_plans:
  - title: {text: "Roof areas", font_size: 16}
    report:
      anchor_point: [14, 10]
      roof_areas: true
      total_area: true
    elements:
      - type: gable_roof
        label: "North wing"
        purpose: main
        anchor_point: [0, 0]
        size: [10, 6]
        height: 3.0            # 45°: F = 60.00, S = 84.85
      - type: single_slope_roof
        label: "Porch"
        anchor_point: [0, 7]
        size: [8, 6]
        height: 2.5            # 22.6°: F = 48.00, S = 52.00 without the extension
        extension: 0.5         # overhang counted in both areas: F = 52.00, S = 56.33
      - type: hipped_roof_octant_right
        label: "Corner NE"
        purpose: main
        anchor_point: [15, 3]
        size: [2.5, 2.5]
        height: 1.75           # 35.0°: F = 3.12, S = 3.81
```

## Implementation Plan

### Phase 1: Numbers

- [x] `RoofAreas` dataclass and `_RoofBase.roof_areas()` from `_roof_surface(height, False)`:
      per-face slope area, footprint and angle; element totals; distinct angles rounded to
      0.1°; footprint centroid.
- [x] `purpose` parameter on `_RoofBase` and the octant / internal octant constructors.
- [x] Unit tests against the verified values above (gable, gable with extension, single
      slope with extension, hipped square and rectangular, external and internal octants)
      and the identity `F = S cos θ` per face for every type and for rotated roofs
      (`orientation_angle` must not change any number).

### Phase 2: Drawing

- [x] `options.Roof.area` in `_RoofBase.draw`: text, placement below the label, rotation.
- [x] Test: with the option off no extra text; on, one `TextBox` per roof with the expected
      strings (`60.0m²/84.9m²`, `45.0°`); per-type override; placement below the label.

### Phase 3: Report

- [x] Extract `_draw_area_column` from `draw_report`; the room output must not change
      (scene goldens of the projects using `report` prove it).
- [x] Roof columns, totals per angle, `roof_areas` in the runner.
- [x] Tests on the texts added to the axes: grouping by `purpose`, only labeled roofs,
      row format and precision, `Total slope area`, one `Footprint at` line per angle
      (roofs of different pitch in one group), `total_area: false` prints no totals.

### Phase 4: Integration & Documentation

- [x] `examples/roofs/roof_areas_demo.yml` (the example above, plus a rectangular hipped
      roof) registered in `tests/conftest.py`; golden files.
- [x] `options.Roof.area` in `examples/roofs/roofs_demo.yml` (golden refresh) so the numbers
      are visible next to each roof type. No report there: that demo is drawn at 1:100, where
      the report's fixed 0.3 m line spacing (a pre-existing limit of `draw_report`) is too
      tight to read; `roof_areas_demo` shows the report at 1:50.
- [x] Reference docs (roof parameters: `purpose`, the `area` option; report: `roof_areas`,
      the totals), README line, this document to Complete.
- [x] Run the `dom_projekt` roof plans of rzuty (scratch copies) and compare the totals with
      the known footprint of the house as a sanity check.

## Testing Strategy

- **Unit, numbers:** `tests/unit/test_roof_areas.py`: hand-computed cases per type
  (for a 10 × 6 gable with `height: 3`: θ = 45.0°, F = 60.00, S = 84.85; with
  `extension_a: 1` add F = 10.00 and S = 14.14), the per-face identity, rotation invariance,
  flat roof (`height: 0`), caching does not break a changed element in tests.
- **Unit, drawing and report:** render on an `Agg` axes and inspect `ax.texts`.
- **Scene goldens:** new `roof_areas_demo`, refreshed `roofs_demo`, unchanged goldens for
  every project with a room `report` (proves the extraction is neutral).
- **Manual:** the `dom_projekt/v4/dach.yml` roof with its 5 gables, 16 octants and 4 single
  slopes; the footprint total per angle should match the plan of the house.

## Decisions (review of 2026-11-16)

- **Text placement with a label:** one line below the label, at the label's point. The
  label itself does not move. Octants draw their label (and so the area text) at 3/4 of
  the depth from their anchor, centred in the triangle's width there: an external octant's
  text sits 1/4 of the way up from the eave, an internal octant's 3/4 of the way up from the
  valley, so the texts of the octants meeting at one apex / valley stay apart (refinement of
  2026-11-16; the centroid put them too close together).
- **Overhangs:** the footprint includes the extensions (it is the projection of the whole
  surface). No fourth "inside the walls" number.
- **Unlabeled roofs:** shown on the drawing, like a room's `inner_area`; the report lists
  labeled roofs only, like rooms.
- **Half gable ends:** walls, not roofs; excluded.
- **`purpose`:** optional on roofs, as on rooms. Roofs without one are listed under
  `Other roof areas:`, exactly like rooms without a purpose under `Other room areas:`.

## Open Questions

None.

## References

- [Markdown Report Refactor](markdown-report-refactor.md): the Markdown elements report is a
  separate feature; this one touches only the drawn `report` on the floor plan.
- Room areas: `Room._calculate_properties`, `Room.draw` (`inner_area`), `FloorPlan.draw_report`.
- Roof surfaces: `_RoofShellGeometry3D._roof_surface` and the per-type `_roof_surface`
  implementations in [geometry_3d.py](../../floor_planner/geometry_3d.py).
