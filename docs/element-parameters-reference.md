# Floor Planner Element Parameters Reference

Parameter reference for the YAML element types of floor_planner, except landscaping elements (vegetation, hardscape, water features, garden structures), which are described in [landscaping-guide.md](landscaping-guide.md).

## Table of Contents
1. [Basic Elements](#basic-elements)
2. [Doors](#doors)
3. [Electricity](#electricity)
4. [Lighting](#lighting)
5. [Info/Annotations](#infoannotations)
6. [Multipurpose/Shapes](#multipurposeshapes)
7. [Rooms](#rooms)
8. [Room Surfaces (Floor & Ceiling)](#room-surfaces-floor--ceiling)
9. [Groups](#groups)
10. [Group Templates](#group-templates)
11. [Includes](#includes)
12. [Roofs](#roofs)
13. [Furniture - Storage](#furniture---storage)
14. [Furniture - Beds](#furniture---beds)
15. [Furniture - Appliances](#furniture---appliances)
16. [Furniture - Bathroom](#furniture---bathroom)
17. [Furniture - General](#furniture---general)
18. [Furniture - Decorations](#furniture---decorations)
19. [Devices](#devices)
20. [External Models - Common](#external-models---common)
21. [External Models - Windows and Doors](#external-models---windows-and-doors)
22. [External Models - Furniture](#external-models---furniture)
23. [External Models - Vegetation](#external-models---vegetation)
24. [Composite Elements](#composite-elements)
25. [Glass Structures](#glass-structures)
26. [Common Parameter Notes](#common-parameter-notes)
27. [Vertical Positioning (v_anchor and height)](#vertical-positioning-v_anchor-and-height)
28. [3D Visualization Parameters](#3d-visualization-parameters)
29. [Floor Plan v_anchor (3D Elevation)](#floor-plan-v_anchor-3d-elevation)
30. [Floor Plan Layers](#floor-plan-layers)

---

## Basic Elements

### WallND
Straight wall without dimensions. For corners of acute or obtuse angles, consider `Polygon` class.

**YAML type:** `wallnd`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the wall (in meters)
- `thickness`: float - thickness of the wall (in meters); walls thinner than 0.01 m are drawn 0.01 m thick and semi-transparent in 2D
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the wall; measured between X-axis and the wall in positive direction (counterclockwise); initial wall is rotated around anchor point
- `color`: str = 'black' - color to use for drawing the wall
- `label`: str | None = None - optional label for the element
- `room_edge`: bool = False - if True, this wall forms the boundary of a room (used for room validation and calculations)
- `v_anchor`: float | None = None - vertical anchor; default from `options.Wall.v_anchor` (see [vertical defaults](#defaults-from-the-options)), else 0.01 m
- `height`: float | None = None - wall height; default from `options.Wall.height`, else 2.7 m
- `textures`: dict | None = None - per-face textures and lighting for the 3D export (see [textures](#textures-per-face-textures-box-elements)); walls also read the extra faces `inside_left`, `inside_right`, `inside_top`, `inside_bottom` (reveals of embedded doors/windows)

### Wall
Wall with dimensions. Same as WallND, but includes a dimension arrow from the anchor point to the end of the wall when dimensions option is enabled.

**YAML type:** `wall`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the wall (in meters)
- `thickness`: float - thickness of the wall (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the wall
- `color`: str = 'black' - color to use for drawing the wall
- `label`: str | None = None - optional label for the element
- `room_edge`: bool = False - if True, this wall forms the boundary of a room
- `v_anchor`, `height`: as for WallND
- `textures`: dict | None = None - per-face textures and lighting for the 3D export (see [textures](#textures-per-face-textures-box-elements)); walls also read the extra faces `inside_left`, `inside_right`, `inside_top`, `inside_bottom` (reveals of embedded doors/windows)

### Window
Window in a wall.

**YAML type:** `window`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the window (in meters)
- `overall_thickness`: float - total thickness of the window (in meters); must be greater than `2 * single_line_thickness`, otherwise a `ValueError` is raised
- `single_line_thickness`: float = -1 - thickness of a single outer line forming window (in meters); defaults to `overall_thickness / 10` if ≤ 0
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the window
- `color`: str = 'black' - color to use for drawing the window
- `label`: str | None = None - optional label for the element

---

## Doors

### Door
Single door: hinged (swinging), sliding or garage (up-and-over).

**YAML type:** `door`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; the door frame corner that is on the same side with hinges and is on the side where the door opens (given `to_the_right` is set to `False`, else it is on the opposite side)
- `doorway_width`: float - width of the doorway (in meters), i.e. width of the door itself plus the width of both sides of the door frame
- `door_width`: float - width of the door itself (in meters)
- `thickness`: float - thickness of the door (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the doorway
- `to_the_right`: bool = False - binary indicator whether the door opens to the right if someone looks at it from the hinges point along the doorway; for `door_type: sliding` it sets the slide direction (True = towards +X of the doorway, False = towards -X); ignored by `door_type: garage`
- `color`: str = 'black' - color to use for drawing the door
- `hinges_point`: float = 0.95 - relative position of the hinges across the door thickness (0.0 = start, 1.0 = end, 0.5 = middle); for a sliding or garage door it sets the depth of the panel within the thickness
- `opening_outside`: bool = False - if True, door opens outward (hinge/panel depth becomes `1 - hinges_point`); if False, door opens inward
- `label`: str | None = None - optional label for the element
- `door_type`: str = 'hinged' - `'hinged'` (swinging door with opening arc; 3D rotation animation) or `'sliding'` (2D: closed panel, dashed open position and slide-direction arrow; 3D slide animation by `door_width`) or `'garage'` (2D: drawn like a window – a hollow rectangle across the opening; 3D: the panel shrinks upwards towards its fixed top edge, translating up by `height × 0.9` while scaling its height to 10 %, which looks like a folding garage door); wall openings are cut the same way for every type; any other value raises `ValueError`
- `wing_thickness`: float | None = None - thickness of the door wing (panel) in meters, used only in 3D; must be greater than 0 and not greater than `thickness`. The wing sits at depth `(thickness - wing_thickness) × hinges depth` inside the doorway and swings around its own face. If not set, the wing fills the whole `thickness`
- `animation_gain`: float = 1.0 - multiplier of the 3D opening motion: a hinged door swings by `90° × animation_gain`, a sliding door slides by `door_width × animation_gain` (e.g. `3` slides it three times its width), a garage door folds `animation_gain` times as much (its top edge stays fixed; a value that would shrink the panel to nothing, above about 1.11, raises `ValueError`). `0` keeps the door closed and a negative value moves it the other way. 2D drawing is not affected

---

## Electricity

### PowerOutlet
Power outlet.

**YAML type:** `power_outlet`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; the center of the segment shared with a wall is anchor point
- `length`: float - length of the power outlet (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the power outlet
- `waterproof`: bool = False - indicator whether the power outlet is waterproof
- `high_voltage`: bool = False - indicator whether the power outlet has 380-400V instead of regular 220-230V
- `low_current`: bool = False - indicator whether the power outlet is designed for low-current appliances (e.g., Wi-Fi router); also can be used for Ethernet outlets
- `line_width`: float = 0.5 - width of lines for matplotlib
- `color`: str = 'black' - color to use for drawing the power outlet
- `label`: str | None = None - optional label for the element

### ElectricalCable
Electrical cable for direct power supply without any outlets.

**YAML type:** `electrical_cable`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; the center of the segment shared with a wall is anchor point
- `symbol_length`: float - length of the symbol, not of the real cable
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the electrical cable
- `n_arcs`: int = 4 - number of turns representing a curved cable
- `line_width`: float = 0.5 - width of lines for matplotlib
- `color`: str = 'black' - color to use for drawing the cable
- `label`: str | None = None - optional label for the element

### GroundCable
Ground (buried) electrical cable drawn as a straight line between two points. Subclass of `Line`.

**YAML type:** `ground_cable`

**Parameters:**
- `first_point`: tuple[float, float] - coordinates of the first end (in meters)
- `second_point`: tuple[float, float] - coordinates of the second end (in meters)
- `width`: float = 1.0 - width of the line for matplotlib
- `style`: str = 'solid' - type of line ('solid', 'dashed', 'dotted', or 'dash_dot')
- `color`: str = 'red' - color to use for drawing the cable
- `label`: str | None = None - optional label for the element
- `print_len`: bool | None = None - if True and `label` is set, the cable length is appended to the label

---

## Lighting

### CeilingLamp
Ceiling lamp represented by a circle and a cross inside.

**YAML type:** `ceiling_lamp`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; here, it is the center of the symbol
- `symbol_diameter`: float - diameter of the symbol (in meters)
- `line_width`: float = 0.5 - width of lines for matplotlib
- `color`: str = 'black' - color to use for drawing the lamp
- `label`: str | None = None - optional label for the element

### WallLamp
Wall lamp (e.g., sconce).

**YAML type:** `wall_lamp`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; here, it is the center of wall connection segment
- `symbol_diameter`: float - diameter of the symbol (in meters)
- `orientation_angle`: float = 0.0 - angle (in degrees) that specifies orientation of the lamp
- `stub_relative_depth`: float = 0.3 - ratio of stub depth to its width
- `line_width`: float = 0.5 - width of lines for matplotlib
- `color`: str = 'black' - color to use for drawing the lamp
- `label`: str | None = None - optional label for the element

### LEDStrip
LED strip.

**YAML type:** `led_strip`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; here, it is the bottom left corner
- `length`: float - length of the strip (in meters)
- `width`: float - width of the strip (in meters)
- `orientation_angle`: float = 0.0 - angle (in degrees) that specifies orientation of the strip
- `line_width`: float = 0.5 - width of lines for matplotlib
- `color`: str = 'black' - color to use for drawing the strip
- `label`: str | None = None - optional label for the element

### Switch
Lighting switch.

**YAML type:** `switch`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; the point shared with a wall is the anchor point
- `symbol_length`: float - length of the symbol, not of the real switch
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the switch
- `two_key`: bool = False - binary indicator whether the switch has two keys
- `pass_through`: bool = False - binary indicator whether there are other switches controlling the same lamp (or lamps)
- `line_width`: float = 0.5 - width of lines for matplotlib
- `color`: str = 'black' - color to use for drawing the switch
- `label`: str | None = None - optional label for the element

---

## Info/Annotations

### DimensionArrow
Dimension arrow.

**YAML type:** `dimension_arrow`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; the leftmost point is anchor point if `orientation_angle == 0`
- `length`: float - length of the arrow (in meters); this value (rounded to 3 decimals) is also placed in the annotation
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the arrow
- `width`: float = 0.01 - width of lines (in meters before scaling)
- `tip_length`: float = 0.1 - length of single arrow tip (in meters before scaling)
- `font_size`: int = 10 - font size
- `annotate_above`: bool = False - if set to True, annotation is placed above the arrow (prior to its rotation)
- `color`: str = 'black' - color to use for drawing the arrow and its annotation
- `label`: str | None = None - optional label for the element

### PointingArrow
Arrow pointing at a spot of the floor plan, with a text description. A single tip points at `anchor_point`; after `length` (the break point) the line continues as a description line at `description_line_angle`, joined with a round joint. `text` is centered on the description line, rotated with it and placed on top of it; for lines heading left (angles in (90°, 270°]) the text is turned by 180° so it is never upside down. Not exported to 3D, and not affected by `embedded_dimensions`.

**YAML type:** `pointing_arrow`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of the pointed spot (the arrow tip)
- `length`: float - length of the arrow from its tip to the break point (in meters); a negative value points it the opposite way
- `text`: str - description text, centered on top of the description line; accepts `{var}` references with an optional format, e.g. `text: "gas meter ({meter_no})"` or `text: "{area:.2f} m²"`
- `orientation_angle`: float = 0 - angle (in degrees) between X-axis and the direction from the tip to the break point, counterclockwise
- `description_line_angle`: float = 0 - angle (in degrees) between X-axis and the description line, counterclockwise from the break point; 0 = horizontal, going right, 180 = horizontal, going left
- `descr_length`: float = min(0.5, |length| / 4) - length of the description line (in meters)
- `width`: float = 0.01 - width of lines (in meters before scaling)
- `tip_length`: float = 0.1 - length of the arrow tip (in meters before scaling)
- `font_size`: int = 10 - font size
- `color`: str = 'black' - color to use for drawing the arrow and its text
- `label`: str | None = None - optional label for the element

```yaml
- type: pointing_arrow
  anchor_point: [3.2, 1.5]
  length: 1.0
  orientation_angle: 45
  description_line_angle: 0   # default: horizontal
  descr_length: 0.8
  text: "gas meter"
```

### TextBox
Text box.

**YAML type:** `text_box`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates (in meters) of anchor point; the center of a text box is its anchor point
- `lines`: list[str] - text lines to be printed
- `font_size`: int = 10 - font size
- `color`: str = 'black' - color to use for drawing the text
- `transparency`: float = 0.75 - transparency (alpha) of the bounding box
- `edgecolor`: str = 'black' - edge color of the bounding box
- `label`: str | None = None - optional label for the element

---

## Multipurpose/Shapes

### Line
Line (solid, dashed, or dotted).

**YAML type:** `line`

**Parameters:**
- `first_point`: tuple[float, float] - coordinates of the first end (in meters)
- `second_point`: tuple[float, float] - coordinates of the second end (in meters)
- `width`: float = 0.5 - width of the line for matplotlib
- `style`: str = 'solid' - type of line ('solid', 'dashed', 'dotted', or 'dash_dot')
- `color`: str = 'black' - color to use for drawing the line
- `label`: str | None = None - optional label, drawn along the line (font size 10) when a label color is configured for `Line`
- `append_len`: bool = False - if True, the line length is added to the rendered label

### Polygon
Polygon. In particular, it can be used for wall corners of acute or obtuse angles.

**YAML type:** `polygon`

**Parameters:**
- `vertices`: list[tuple[float, float]] - list of vertices coordinates (in meters)
- `line_width`: float = 0.1 - width of lines for matplotlib
- `color`: str = 'black' - fill and edge color of the polygon
- `label`: str | None = None - optional label for the element

### Circle
Filled circle.

**YAML type:** `circle`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of the center (in meters)
- `radius`: float - radius of the circle (in meters)
- `color`: str = 'black' - fill and edge color of the circle
- `label`: str | None = None - optional label for the element

---

## Rooms

### Room
Room defined by 4 walls forming a rectangle, with optional other elements. A room is a specialised `Group`: it needs exactly 4 walls (`wall` / `wallnd`) with `room_edge: true` – 2 horizontal (rotation 0 or 180) and 2 vertical (rotation 90 or 270) – whose outer corners form an axis-aligned rectangle. Any number of additional elements (windows, doors, furniture, nested groups, `floor` / `ceiling`) may be added. Inner/outer dimensions, areas and corners are computed from the room-edge walls.

**YAML type:** `room`

**Parameters:**
- `elements`: list - child element definitions (required, must not be empty); child coordinates are relative to `anchor_point`
- `anchor_point`: tuple[float, float] = (0, 0) - room reference point; may use variable expressions
- `color`: str = 'black' - default color for child `wall` / `wallnd` elements that have no explicit `color`
- `label`: str | None = None - optional label; drawn at the inner bottom-left corner when `Room.label_color` is set, and required for the room to be listed in the floor plan `report`
- `purpose`: str | None = None - optional purpose (e.g. living space, outdoor, storage); the `report` area list groups labeled rooms by `purpose` under the heading "`<purpose>` room areas:" (rooms without a purpose go under "Other"), each group with its own total
- `vars`: dict = {} - scoped variables (alias: `constants`), same rules as for [Group](#group)
- `embedded_dimensions`: bool = True - if `false`, `dimension_arrow` elements defined within the room (including nested groups/rooms) are not rendered; same rules as for [Group](#group). Does not affect the `dimensions` display option below
- `id`, `macros`, `force_macros`, `include`, `macro` as for [Group](#group). Any other key (also `layer`, `from_template`, `repeat_count`, `repeat_next`) is an error naming the room and, when one is close, the key probably meant

**Display options** (`default_options.Room` or per-floor-plan `options.Room`):
- `label_color`: str - color of the room label
- `dimensions`: bool = False - draw inner horizontal and vertical dimension arrows
- `inner_area`: bool = False - show inner area (m²) in the room centre
- `inner_corner_label_color`: str - color for inner corner coordinate labels
- `outer_corner_label_color`: str - color for outer corner coordinate labels
- `embedded_dimensions`: bool = True - default for the `embedded_dimensions` parameter of every room on the floor plan; a value set on the room itself wins

**Floor plan report** (`report` key of a floor plan): `anchor_point`, `areas` (list labeled room inner areas), `roof_areas` (list labeled roofs: `<label>: <footprint>m²/<slope>m² <pitch>°`, 0.01 m² and 0.1°, in their own columns after the room columns, grouped by the roof's `purpose`), `total_area` (per column: the sum of the room areas; for roofs the total slope area and the footprint for each pitch in use), `notes` (list of strings), `fontsize` = 11.

**Note:** `from_template` is not supported for `room` (only `group` applies templates).

---

## Room Surfaces (Floor & Ceiling)

Floor and ceiling are special child elements of a `room`. They are **3D-only** — invisible in 2D plans — and their `anchor_point` and `size` are automatically derived from the room's internal corners. Do **not** specify `anchor_point` or `size` in YAML; the room injects these automatically. They are only recognised directly inside a `room`'s `elements` list.

### Floor
Room floor plane. Spans the full interior of the room at floor level.

**YAML type:** `floor`

**Parameters (all optional):**
- `v_anchor`: float | None = None — override vertical anchor; default from `options.Floor.v_anchor` (see [vertical defaults](#defaults-from-the-options)), else `VertInfoFloors` = 0.0 m
- `height`: float | None = None — override slab thickness; default from `options.Floor.height`, else 0.02 m
- `label`: str | None = None — optional label
- `id`: str | None = None — optional explicit ID
- `textures`: dict | None = None — per-face textures and lighting (3D export), see [textures](#textures-per-face-textures-box-elements)

**Example:**
```yaml
- type: room
  anchor_point: [0, 0]
  color: black
  elements:
    - type: wall
      ...
    - type: floor
    - type: floor          # with overrides
      v_anchor: 0.0
      height: 0.05
```

### Ceiling
Room ceiling plane. Spans the full interior of the room at ceiling level.

**YAML type:** `ceiling`

**Parameters (all optional):**
- `v_anchor`: float | None = None — override vertical anchor; default from `options.Ceiling.v_anchor` (see [vertical defaults](#defaults-from-the-options)), else `VertInfoCeilingSurface` = 2.69 m
- `height`: float | None = None — override slab thickness; default from `options.Ceiling.height`, else 0.01 m
- `label`: str | None = None — optional label
- `id`: str | None = None — optional explicit ID
- `textures`: dict | None = None — per-face textures and lighting (3D export), see [textures](#textures-per-face-textures-box-elements)

**Example:**
```yaml
- type: room
  anchor_point: [0, 0]
  color: black
  elements:
    - type: wall
      ...
    - type: ceiling
    - type: ceiling        # with overrides
      v_anchor: 3.0
      height: 0.02
```

**Note:** A room may contain both a `floor` and a `ceiling` entry simultaneously. Floor color is fixed (`brown`), ceiling color is fixed (`white`).

---

## Groups

### Group

A lightweight container that positions child elements relative to a shared `anchor_point`.  Unlike `Room`, a `Group` has no structural requirements — it does not need walls and imposes no validation on its contents.  Groups can be nested recursively: a child element of type `group` (or `room`) is fully resolved before it is added to the parent.

**YAML type:** `group`

**Parameters:**
- `anchor_point`: tuple[float, float] = (0, 0) — origin for all child coordinates; child `anchor_point`, `first_point` and `second_point` values are expressed relative to this point. It is resolved in the group's own scope (it can use the group's `vars`) and, for a nested group, is relative to the parent's anchor; without it, a nested group sits at the parent's anchor
- `color`: str = 'black' — default wall color inherited by child `wall` / `wallnd` elements that have no explicit `color`
- `label`: str | None = None — optional informational label
- `vars`: dict = {} — scoped variables (alias: `constants`); evaluated in order after global vars; each can reference global vars, parent-container vars and previously defined vars of this group using arithmetic expressions; nested containers inherit them
- `elements`: list = [] — child element definitions; each must have a `type` key
- `from_template`: str | None = None — name of a registered group template; see [Group Templates](#group-templates)
- `embedded_dimensions`: bool = True — if `false`, `dimension_arrow` elements defined within the group are not rendered (they are skipped when the group is built). Applies to nested groups and rooms too: a nested container cannot set it back to `true`, but a nested container may set it to `false` while its parent keeps its own arrows. Can also be set in a template and overridden by the instance. When the group does not set it, the default comes from the floor plan option `options.Group.embedded_dimensions` (or `default_options.Group`), then `true`. `options.Group` applies to groups only; rooms use `options.Room`
- `repeat_count`: int | str = 1 — how many times the group's elements are created: a whole number ≥ 0, a variable or an expression (`5`, `n`, `n - 1`; `5.0` is accepted). Evaluated once, after `vars`. `0` creates nothing, so a count taken from a `0`/`1` variable works as a condition. Limit: 10 000 per group. See [Repetition](#repetition)
- `repeat_next`: dict = {} — `variable: expression` pairs giving the values of the group's own `vars` for the next iteration; see [Repetition](#repetition)
- `id`: str | None = None — explicit ID (default: generated from the class name and label); `macros`, `force_macros`, `include`, `macro`: see [Includes](#includes)
- **Any other key is an error** naming the group (or the group template holding it) and, when one is close, the key probably meant: `force_macro` → "did you mean 'force_macros'?". A `layer` key is an error too: a container has no layer; put its elements on one with a forced macro `{layer: name}`

**Merge rules when `from_template` is used:**
- template `vars` supply defaults; instance `vars` override them
- template `repeat_next` entries come first; instance `repeat_next` entries override or are added (per variable, like `vars`)
- template `elements` come first; instance `elements` are appended after
- any other instance key (`anchor_point`, `color`, `label`, `repeat_count`, …) overrides the template value

**Example — standalone group:**
```yaml
- type: group
  label: "bathroom"
  anchor_point: [5, 2]
  vars:
    w: 2.5
    h: 2.0
    t: 0.15
  elements:
    - type: wall
      anchor_point: [0, 0]
      length: w
      thickness: t
      orientation_angle: 0
      color: black
    # ... more elements
```

**Example — nested groups:**
```yaml
- type: group
  label: "apartment"
  anchor_point: [0, 0]
  elements:
    - type: group
      label: "kitchen corner"
      anchor_point: [3, 0]   # relative to parent anchor
      elements:
        - type: text_box
          anchor_point: [0, 0]
          lines: ["kitchen"]
          font_size: 10
          color: gray
          edgecolor: none
```

**Note:** `Group` itself draws nothing — only its children are rendered. A `group` can contain a `room` as a child. String fields of children (e.g. `color`, `label`) can reference string vars with `{var_name}`.

### Repetition

A group creates its `elements` `repeat_count` times. The first iteration uses the values from `vars`; after each iteration except the last, `repeat_next` computes the next values:

```yaml
- type: group
  vars:
    anchor_x: 100
  repeat_next:
    anchor_x: anchor_x + 10      # 100, 110, 120, ..., 190
  repeat_count: 10
  anchor_point: [anchor_x, 0]    # resolved again on every iteration
  elements:
    - type: tree
      anchor_point: [0, 0]
      diameter: 1.2
      label: tree                # tree_i1 ... tree_i10
```

Rules:
- `repeat_next` can only change variables defined in the group's own `vars`; a variable that exists only outside the group, or nowhere, raises an error. To step an outer value, cover it locally first: `vars: {x: x}`
- the right-hand side can use any visible variable (the group's, outer containers', global)
- entries are applied in order: a later entry sees the new value of an earlier one
- `vars` that depend on a changed variable are not recomputed; recompute them in `repeat_next` if needed: `repeat_next: {x: x + 1, x2: x + 1}`
- an expression that does not give a number for a numeric variable (e.g. a typo: `x + ofset`) raises an error
- there is no built-in loop index; use an ordinary variable (`vars: {i: 1}`, `repeat_next: {i: i + 1}`)
- with `repeat_count` above 1, the `label` and explicit `id` of everything created in iteration N (elements, nested groups and rooms, walls, floors) get `_i<N>` appended (N from 1). Nested repetitions append the outer one first: `apple_i2_i3`. The repeating group's own `label` / `id` is not changed. With a count of 0 or 1 nothing is appended
- a warning is printed for `repeat_next` without `repeat_count`, and for `repeat_count` above 1 without `repeat_next` (all copies on top of each other)
- **nesting:** an inner repeating group is created again, with fresh `vars`, on every outer iteration, so its counters start over and its `repeat_count` may depend on outer variables
- **templates:** a template and its instance form one group with one repetition; an instance can change the repetition by overriding `vars` (e.g. the count or the step), and its own `elements` are repeated too. For two levels, put a template instance inside a repeating group
- **rooms** cannot repeat: `repeat_count` / `repeat_next` on a `room` raises an error. Put the room in a repeating group instead

Example with all cases: `examples/templates/groups/repeat_demo/project_main.yml`.

---

## Group Templates

Group templates are reusable group blueprints.  They are **never instantiated directly** — they only exist to be referenced by `group` instances via `from_template`.

### Defining templates

Templates can be defined in two places:
- the top-level `group_templates` key of the main config;
- a `group_templates` key inside an external file referenced from `reusable_elements` or included with `type: <file>.yml` (dict format with optional `group_templates` and `elements` keys; see [Includes](#includes)). On a name collision, a file template overrides the main-config one.

Templates cannot be defined inside element lists.

```yaml
group_templates:

  small_office:
    vars:
      room_w: 3.5
      room_h: 2.8
      wall_t: 0.15
      window_w: 1.2
    elements:
      - type: wall
        anchor_point: [0, 0]
        length: room_w
        thickness: wall_t
        orientation_angle: 0
        color: black
      # ... remaining walls, windows, doors
```

External reusable file (`reusable_elements: {offices: "offices.yml"}`):
```yaml
group_templates:
  small_office: { ... }
elements:            # optional; used via inherited_elements: [offices]
  - type: group
    from_template: small_office
```

Templates support the same keys as a `group` (`vars`, `elements`, `anchor_point`, `color`, `label`).  A template **must not** contain `from_template` itself — template composition is not supported (raises an error). Referencing an unknown template name also raises an error.

### Using a template

Reference a template with `from_template` in a `group` element (`room` does not support it):

```yaml
- type: group
  from_template: small_office      # inherit vars and elements
  anchor_point: [0, 0]             # overrides template anchor_point (if any)
  vars:
    room_w: 5                      # override one template var
    wall_t: 0.2                    # override another
  elements:
    - type: text_box               # APPENDED after template elements
      anchor_point: [0.3, 0.3]
      lines: ["office A"]
      font_size: 9
      color: gray
      edgecolor: none
```

**Merge rules (summary):**

| Key | Result |
|-----|--------|
| `vars` | template values are defaults; instance values override |
| `elements` | template list first, instance list appended |
| any other key (`anchor_point`, `color`, `label`, …) | instance wins if present, else template |

**Multiple instances from the same template:**

```yaml
group_templates:
  bedroom:
    vars: {w: 3, h: 3.5, t: 0.15}
    elements: [ ... ]

floor_plans:
  - elements:
      - type: group
        from_template: bedroom
        anchor_point: [0, 0]
        label: "bedroom 1"

      - type: group
        from_template: bedroom
        anchor_point: [4, 0]
        label: "bedroom 2"
        vars:
          w: 4          # wider variant
```

**Note:** Templates are registered once per config load and are available to all groups (including nested ones) in all floor plans and reusable elements of that config file.

---

## Includes

An element entry whose `type` is a path to a YAML file (ending `.yml` or `.yaml`) is replaced by the elements of that file, in place and in order:

```yaml
elements:
  - type: wall
    ...
  - type: rooms/kitchen.yml          # relative to the folder of this file
  - type: /home/me/common/dims.yml   # absolute (~ is expanded too)
```

- **Where:** in any element list: a floor plan's `elements`, a `group`, a `room` (walls, windows, `floor` / `ceiling`, ...), a repeating group, a group template, inline `reusable_elements` and the files of `reusable_elements`.
- **Variables:** includes are expanded when the YAML is loaded, before variables are resolved, so the included elements use the variables visible where they land: the global `vars` and the `vars` of every enclosing group or room, including the current values of a repetition. The same file included in two groups with different `vars` gives different results.
- **The included file** holds a list of elements, or a mapping with `elements` (a list) and optionally `group_templates` (registered like those of [reusable element files](#defining-templates)). An empty file adds nothing. A file of the form `- type: group ...` adds a sub-group.
- **Nesting:** an included file can include other files; its paths are relative to its own folder.
- **The same file** can be included any number of times, in one or several parents. A file that includes itself, directly or through other files, is an error naming the chain (`a.yml -> b.yml -> a.yml`).
- **No other keys** on the include entry (`vars`, `anchor_point`, `label`, `repeat_count`, ... are errors). To give included elements variables, an offset or a repetition, put the include in a group:

```yaml
- type: group
  anchor_point: [5, 0]
  vars: {okap: 0.7}
  elements:
    - type: roof/west_wing.yml   # uses okap
```

- **Names:** explicit `id`s and `label`s of a file included twice are repeated as written (inside a repeating group they get `_i<N>` as usual).
- **Textures** named in included files are also searched relative to the folders of the included files.

### Including variables

`vars` (the global `vars`, and those of a `group`, `room` or group template) may be a list of variable files and mappings, merged in order:

```yaml
vars:
  - common/sizes.yml      # variable file, relative to this file (or absolute)
  - wall_t: 0.2           # local values: may override and use the file's
    room_d: 4
```

- `vars: common/sizes.yml` is short for a list with one file.
- **The variable file** is a mapping `name: value`, or the same written as a `vars:` section, or a list of variable files and mappings (so variable files can include other variable files, relative to their own folder). An empty file adds nothing.
- **Repeated names:** the later entry wins, silently when it is the parent's own mapping (that is the point: common values, local changes). An overridden variable keeps its position, so variables after it that are computed from it use the new value. A *file* redefining a name set by an earlier entry prints a warning.
- **Scopes** stay as they are: variables included into a group or room are that container's own and shadow outer ones inside it.
- **Global vars** are taken as written, as without includes (they are not evaluated as expressions), so keep values in files used as global vars plain numbers or strings.
- Circular includes are errors, as for elements.

### Including parameters

Any mapping (an element, a group, a room, a template, the settings file itself) may take parameters from files with the `include` key: a file name or a list of them.

```yaml
- type: gable_roof
  anchor_point: [0, 0]
  size: [8, 6]
  include: common/roof_style.yml    # e.g. textures, inner_height, roof_thickness, v_anchor
  label: W
```

```yaml
# common/roof_style.yml
inner_height: 0
textures:
  underside:
    texture: surface/white-grayish-plain.jpg
    diffuse: [1.15, 1.15, 1.18]
```

- **Defaults:** the included parameters are defaults: the mapping's own keys win, wherever `include` stands among them. With a list of files, a later file wins over an earlier one.
- **Merging:** nested mappings (e.g. `textures`, or one face within it) are merged key by key, so the element can change only `textures.underside.diffuse` and keep the file's `texture`. Lists (`size`, `anchor_point`, `elements`, ...) and other values are replaced as a whole. `vars` are merged like a `vars` list: the file's first, then the mapping's own (which win).
- **Values** are taken as written and resolved where they land, so they may use the variables visible there (`v_anchor: ceiling_h + wieniec_h`).
- **The parameter file** holds a mapping; it may include other parameter files (`include`), variable files and elements, relative to its own folder. It may even supply `type`. An empty file adds nothing. Circular includes are errors.

### Macros

A macro is a named set of parameters, defined in a `group`, a `room` or a group template (`macros`) and used with the `macro` key (a name or a list of names):

```yaml
- type: group
  label: DACH
  macros:
    roof:
      v_anchor: wysokosc_sufitu + g_wysokosc_wieniec
      height: g_wysokosc_dachu
    flat_ceiling:
      macro: roof                   # a macro may use macros
      inner_height: 0
      textures:
        underside: {texture: surface/white-grayish-plain.jpg, diffuse: [1.15, 1.15, 1.18]}
  elements:
    - type: gable_roof
      macro: flat_ceiling           # or a list: [roof, other]
      anchor_point: [0, 0]
      size: [8, 6]
```

- **Use:** a macro inserts its parameters like an [`include` file](#including-parameters): they are defaults (the mapping's own keys win; with a list of macros a later one wins), nested mappings (`textures`) merge key by key, lists and other values are replaced, `vars` combine. The values are resolved where they land, with the variables visible there.
- **Precedence** on one mapping: `include` files, then macros, then its own keys.
- **Scope:** a macro is visible in its container and everything inside it: elements, nested groups and rooms, element includes landing there, and the container's own `macro` key. A nested container's macro of the same name overrides the outer one inside it (and may be based on it: `dim: {macro: dim, color: orange}`).
- **Not global:** `macros` at the top of the settings or in a floor plan is an error; wrap the elements in a group. Macros of a group do not reach group templates used inside it (`from_template`): a template sees only its own `macros`.
- **A macro body** may use the macros visible where it is defined: outer ones and those defined before it in the same section; and `include` files (relative to the file defining the macro).
- **Macro files:** `macros` may be a file name or a list of macro files and mappings, merged like [`vars`](#including-variables): a later entry wins and keeps the position of the earlier one (macros after it that use it get the new one); a *file* redefining a name of an earlier entry prints a warning. A macro file is a mapping `name: parameters`, the same written as a `macros:` section, or a list of macro files and mappings.
- **Errors:** an unknown macro name lists the macros visible there. A parameter the element does not take (for example `draw_edge_a` from a macro used on an octant) is an error naming the element and the parameter. Unused macros are not reported.

#### Forced macros

A container can add macros to all its elements without writing `macro` on each of them, with `force_macros`: a mapping of visible macro names to the element types they apply to (one type, a list of types, or nothing for every element). A list of names or one name is short for "every element":

```yaml
- type: room
  label: ŁAZIENKA
  macros:
    sciana: {color: orange, room_edge: true}
    wymiar: {font_size: 8, tip_length: 0.1}
  force_macros:
    sciana: [wall, wallnd]          # only on these types
    wymiar: dimension_arrow
  elements:
    - type: wall                    # gets color and room_edge
      ...
    - type: dimension_arrow         # gets font_size and tip_length
      ...
    - type: toilet                  # gets nothing
```

- **Reach:** everything inside the container, including the elements of nested groups and rooms (and their floor / ceiling), of element includes landing there and of `include` parameter files. Never the nested containers themselves (give them `macro`). An inner container adds its own `force_macros` to the outer ones. Like macros, forced macros do not reach the elements of a group template used inside (`from_template`); a template's own `force_macros` covers its own elements only.
- **Precedence** on an element: `include` files, then forced macros (outer first, later wins), then the element's own `macro`, then its own keys. An element overrides a forced value simply by writing the key.
- **The type filter** is needed in mixed containers: a forced parameter the element does not take is the same error as for `macro`. Type names are not checked against the registry; a misspelt type matches nothing.
- **Errors:** an unknown macro name, `force_macros` outside a group, room or template, a type filter that is not a type or list of types, or one that names `group` or `room`.

Example of all the includes and macros: `examples/templates/includes_demo/project_main.yml`.


## Roofs

Roof elements are drawn in 2D as dashed footprint outlines (dotted lines show eave extensions) and generate proper sloped geometry in 3D. Default vertical level is `VertInfoRoof`: `v_anchor` = 2.70 m (top of walls), `height` = 2.5 m.

**Common roof parameters:**
- `anchor_point`: tuple[float, float] - bottom-left corner of the footprint (for octants: apex / valley point, also the rotation pivot)
- `size`: tuple[float, float] - (x_size, z_size) in meters: x = left/right, z = up/down in plan view
- `height`: float | None = None - ridge height above `v_anchor`; default 2.5 m
- `v_anchor`: float | None = None - 3D height of the roof base; default 2.70 m
- `orientation_angle`: float = 0 - rotation in degrees around `anchor_point` (for `gable_roof` default is None, see below)
- `color`: str = '#8B4513' - outline color in 2D; `'invisible'` hides it
- `label`: str | None = None - optional label, drawn at the footprint centre
- `purpose`: str | None = None - groups the roof in the floor plan [`report`](#room) (`roof_areas`), like a room's `purpose`; roofs without one are listed under "Other roof areas:" (not for half gable ends)
- `roof_thickness`: float = 0.4 - thickness (vertical offset) of the roof shell in 3D (not for half gable ends)
- `inner_height`: float | None = None - 3D only: rise of the underside (ceiling) plane above `v_anchor`, measured like `height` (for internal octants: valley to eave); None = `height`, i.e. the underside parallel to the outer surface. The underside and the outer surface both start at the eave line (the outer one `roof_thickness` higher), so only the angle of the underside changes: lower than `height` for a scissor truss (the shell is `height + roof_thickness - inner_height` thick at the ridge), `0` for a flat ceiling. Any value is accepted (also negative or above `height + roof_thickness`, where the underside crosses the outer surface). With an eave extension the underside bends at the eave line of the footprint: the bottom of the overhang runs at the angle of the roof (parallel to the outer surface), hanging from the underside's eave line, so the overhang keeps its thickness (`roof_thickness`; for internal octants `height + roof_thickness - inner_height`). Not for half gable ends
- `draw_edge_a`: bool = True - draw the footprint edge perpendicular to the ridge at local 0 (rectangular roofs)
- `draw_edge_b`: bool = True - draw the footprint edge perpendicular to the ridge at the far end (rectangular roofs)
- `textures`: dict | None = None - per-face textures for the 3D export; faces: the slopes of the roof type (below), `underside`, `edges`; see [Roof faces](#roofs-per-face-textures)

Ridge direction for 2D drawing of rectangular roofs: along X when `orientation_angle` is given (any value) or `x_size >= z_size`; otherwise along Z.

**Display options** (`default_options.Roof` or per-floor-plan `options.Roof`, for all roof types; one type can override, e.g. `options.GableRoof`):
- `label_color`: str - color of the roof label
- `area`: bool = False - print the roof's areas at the label point, one line below the label when one is drawn, in the style of a room's `inner_area`: `<footprint>m²/<slope>m²` (0.1 m²) over the pitch (0.1°), e.g. `60.0m²/84.9m²` and `45.0°`

**Roof areas** (see [docs/features/roof-areas.md](features/roof-areas.md)): the *slope area* is the area of the roof's outer surface, the *footprint* its projection on the plan, extensions (overhangs) included, and the *pitch* follows from `footprint = slope × cos(pitch)`. They are computed from the same surface the 3D export builds, so every roof type is covered (not half gable ends, which are walls). `roof.roof_areas()` returns them (`RoofAreas`: `slope`, `footprint`, `angles`, per-face values).

### GableRoof
Two sloping planes meeting at a ridge (no gable-end triangles; add `half_gable_end` elements for those).

**YAML type:** `gable_roof`

**Parameters:** common roof parameters, plus:
- `orientation_angle`: float | None = None - when None, the ridge follows the longer side; when set, the ridge always runs along local X
- `extension_a`: float = 0 - horizontal overhang of the "a" slope (z = 0 side if ridge along X, x = 0 side if along Z), slope angle preserved
- `extension_b`: float = 0 - horizontal overhang of the "b" slope (z = z_size side / x = x_size side)
- `draw_ridge`: bool = True - draw the ridge line in 2D

**Faces for `textures`:** `slope_side_a` (the slope `extension_a` extends), `slope_side_b` (the slope `extension_b` extends), `underside`, `edges`. See the side table under [Roof faces](#roofs-per-face-textures).

### HippedRoof
All four sides slope toward the centre; square plan gives a pyramid, rectangular plan a short ridge with hip faces at the short ends.

**YAML type:** `hipped_roof`

**Parameters:** common roof parameters.

**Faces for `textures`:** `slope_front`, `slope_back`, `slope_left`, `slope_right` (the slope facing local −Z, +Z, −X, +X; hips included), `underside`, `edges`.

### SingleSlopeRoof
Mono-pitch (lean-to) roof: low eave along local z = 0 at `v_anchor`, high eave along z = z_size at `v_anchor + height`. No gable end caps.

**YAML type:** `single_slope_roof`

**Parameters:** common roof parameters, plus:
- `extension`: float = 0 - horizontal overhang of the low eave (z < 0 side)
- `draw_ridge`: bool = True - draw the high-eave edge in 2D

**Faces for `textures`:** `slope`, `underside`, `edges`.

### HippedRoofOctantLeft / HippedRoofOctantRight
1/8 of a pyramid: right-angle triangle in plan from the apex (`anchor_point`, high) down to the eave. With `orientation_angle` = 0 it points in +z; the edge midpoint is at (0, z_size) and the base corner at (−x_size, z_size) for left or (+x_size, z_size) for right. For a 2d×2d pyramid use `size: [d, d]`; combine 4 left + 4 right at 0/90/180/270°.

**YAML type:** `hipped_roof_octant_left`, `hipped_roof_octant_right`

**Parameters:** common roof parameters (without `draw_edge_a/b`), plus:
- `extension`: float = 0 - horizontal eave overhang, slope angle preserved
- `draw_long_edge`: bool = True - draw the hypotenuse (apex → corner) in 2D
- `draw_short_edge`: bool = False - draw the leg apex → midpoint in 2D; the eave edge is always drawn

**Faces for `textures`:** `slope`, `underside`, `edges`.

### HippedInternalOctantLeft / HippedInternalOctantRight
Inverted octant for inside corners / valleys: same plan triangle as the external octant, but `anchor_point` is the low valley point (at `v_anchor`) and the eave edge is high (`v_anchor + height`). 8 pieces around one point form a drain-to-centre roof. Drawn with dash-dot lines.

**YAML type:** `hipped_internal_octant_left`, `hipped_internal_octant_right`

**Parameters:** common roof parameters (without `draw_edge_a/b`), plus:
- `extension`: float = 0 - horizontal overhang of the high eave edge
- `draw_long_edge`: bool = True - draw the hypotenuse (valley → corner) in 2D
- `draw_short_edge`: bool = False - draw the leg valley → midpoint in 2D
- `draw_ridge`: bool = True - draw the high edge (midpoint → corner) in 2D

**Faces for `textures`:** `slope`, `underside`, `edges`.

### HalfGableEnd / HalfGableEndGlass
Half of the triangular wall that closes the end of a `gable_roof`: a wall with a sloped top. It is 0 high at `anchor_point` (where the roof slope starts rising) and `height` high at the far end of `length` (under the ridge). Two half gable ends on opposite slopes, one rotated by 180° against the other, close one end of the roof. `half_gable_end` is opaque, `half_gable_end_glass` transparent. In 2D the footprint is drawn as a hollow rectangle with dashed edges; in 3D it is a prism with a right-triangle cross-section.

**YAML type:** `half_gable_end`, `half_gable_end_glass`

**Parameters** (as `wall`, without `room_edge`):
- `anchor_point`: tuple[float, float] - start of the slope; bottom-left corner of the footprint if `orientation_angle == 0`
- `length`: float - horizontal distance from the anchor to the ridge (half of the roof span)
- `thickness`: float - wall thickness
- `orientation_angle`: float = 0 - rotation in degrees around `anchor_point`
- `height`: float | None = None - rise from `v_anchor` to the ridge; default 2.5 m (as `gable_roof`)
- `v_anchor`: float | None = None - 3D height of the base (top of the walls below); default 2.70 m (as `gable_roof`)
- `color`: str = 'grey' - 2D outline color; `'invisible'` hides it
- `label`, `id` - as for `wall` (drawn when `label_color` / `id_color` is set under `HalfGableEnd` or `HalfGableEndGlass` in the options)
- `textures` - per-face textures (see [textures](#textures-per-face-textures-box-elements)); faces: `front`, `back` (the triangles), `right` (the rectangle under the ridge), `bottom`, `top` (the slope)

Use the roof's `v_anchor` and `height`. With the ridge of a 10 × 6 m roof along X (`orientation_angle: 0`), its ends are at x = 0 and x = 10, and the slopes rise along y. Turning a wall by 180° also moves its thickness to the other side of the anchor line, so the second half is anchored `thickness` further in.

**Example** (from `examples/roofs/roofs_demo.yml`, rotated roof with the ridge along Y at x = 33):
```yaml
- type: gable_roof
  anchor_point: [36, 44]
  size: [10, 6]
  height: 3.0
  v_anchor: 2.7
  orientation_angle: 90

# End at y = 44: one half on each slope
- type: half_gable_end
  anchor_point: [30, 44]
  length: 3
  thickness: 0.2
  height: 3.0
  v_anchor: 2.7

- type: half_gable_end
  anchor_point: [36, 44.2]
  length: 3
  thickness: 0.2
  orientation_angle: 180
  height: 3.0
  v_anchor: 2.7
```

---

## Furniture - Storage

### GenericStorage
Storage box.

**YAML type:** `generic_storage`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the storage box (in meters)
- `thickness`: float - thickness of the storage box (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the storage box
- `color`: str = 'black' - color to use for drawing the storage box
- `label`: str | None = None - optional label for the element
- `height`: float | None = None - height of the storage box (in meters); if None, defaults to 2.0
- `v_anchor`: float | None = None - vertical anchor (in meters above floor); if None, uses the default level (0.04)

### Storage60
Storage box with thickness of 60 cm.

**YAML type:** `storage60`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the storage box (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the storage box
- `color`: str = 'black' - color to use for drawing the storage box
- `label`: str | None = None - optional label for the element
- `height`: float | None = None - height of the storage box (in meters); if None, defaults to 2.0
- `v_anchor`: float | None = None - vertical anchor (in meters above floor); if None, uses the default level (0.04)

**Note:** Thickness is fixed at 0.6 meters.

### Storage40
Storage box with thickness of 40 cm.

**YAML type:** `storage40`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the storage box (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the storage box
- `color`: str = 'black' - color to use for drawing the storage box
- `label`: str | None = None - optional label for the element
- `height`: float | None = None - height of the storage box (in meters); if None, defaults to 2.0
- `v_anchor`: float | None = None - vertical anchor (in meters above floor); if None, uses the default level (0.04)

**Note:** Thickness is fixed at 0.4 meters.

### Tabletop
Tabletop element.

**YAML type:** `tabletop`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the tabletop (in meters)
- `thickness`: float = 0.6 - thickness of the tabletop (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the tabletop
- `color`: str = 'black' - color to use for drawing the tabletop
- `label`: str | None = None - optional label for the element

**Note:** Height is fixed at the default 0.75 m.

---

## Furniture - Beds

### DoubleBed
Double bed.

**YAML type:** `double_bed`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the bed
- `color`: str = 'grey' - color to use for drawing the bed
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at length=2.15m, thickness=1.7m, height=0.5m.

### SingleBed
Single bed.

**YAML type:** `single_bed`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the bed
- `color`: str = 'grey' - color to use for drawing the bed
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at length=2.0m, thickness=0.9m, height=0.5m.

---

## Furniture - Appliances

### Dishwasher
Dishwasher appliance.

**YAML type:** `dishwasher`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at 0.6m × 0.6m, height 0.72m.

### Fridge
Refrigerator appliance.

**YAML type:** `fridge`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `length`: float = 0.6 - length of the appliance (in meters)
- `thickness`: float = 0.6 - thickness of the appliance (in meters)
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element

**Note:** Height is fixed at 1.8m.

### Freezer
Freezer appliance.

**YAML type:** `freezer`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `length`: float = 0.6 - length of the appliance (in meters)
- `thickness`: float = 0.6 - thickness of the appliance (in meters)
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element

**Note:** Height is fixed at 1.8m.

### WashingMachine
Washing machine appliance.

**YAML type:** `washing_machine`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at 0.6m × 0.6m, height 0.85m.

### Dryer
Dryer appliance.

**YAML type:** `dryer`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at 0.6m × 0.6m, height 0.85m.

### Stovetop
Stovetop appliance.

**YAML type:** `stovetop`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at 0.6m × 0.6m, height 0.85m.

### SingleSink
Single sink appliance.

**YAML type:** `single_sink`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element
- `depth`: float | None = None - depth of the cavity in 3D (in meters), measured down from the top; must be greater than 0 and smaller than the height; default 0.8 of the height
- `vessel_wall_thickness`: float | None = None - thickness of the walls around the cavity in 3D (in meters); must be greater than 0 and smaller than half of min(length, thickness); default 0.1 of min(length, thickness)

**Note:** Dimensions are fixed at length=0.9m, thickness=0.6m, height=0.9m. See [Vessel elements](#vessel-elements-hollow-3d-shape) for the 3D shape and the `inside_*` textures.

### DoubleSink
Double sink appliance.

**YAML type:** `double_sink`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the appliance
- `color`: str = 'grey' - color to use for drawing the appliance
- `label`: str | None = None - optional label for the element
- `depth`: float | None = None - depth of the cavity in 3D (in meters), measured down from the top; must be greater than 0 and smaller than the height; default 0.8 of the height
- `vessel_wall_thickness`: float | None = None - thickness of the walls around the cavity in 3D (in meters); must be greater than 0 and smaller than half of min(length, thickness); default 0.1 of min(length, thickness)

**Note:** Dimensions are fixed at length=1.2m, thickness=0.6m, height=0.9m. See [Vessel elements](#vessel-elements-hollow-3d-shape) for the 3D shape and the `inside_*` textures.

### TV
Flat TV set with a 16:9 screen; length and height are derived from the screen diagonal.

**YAML type:** `tv`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `diagonal`: float - screen diagonal (in inches); aspect ratio 16:9 is assumed
- `thickness`: float = 0.2 - thickness of the TV (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the TV
- `color`: str = 'black' - color to use for drawing the TV outline (fill is grey `#A2A2A2`)
- `label`: str | None = None - optional label for the element
- `v_anchor`: float = 0.80 - vertical anchor (in meters above floor)

**Note:** length = diagonal × 0.0254 × 16/√(16²+9²), height = diagonal × 0.0254 × 9/√(16²+9²) (e.g. 55" gives ≈1.22m × 0.68m).

---

## Furniture - Bathroom

### Shower
Shower stall.

**YAML type:** `shower`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the fixture
- `color`: str = 'black' - color to use for drawing the fixture
- `label`: str | None = None - optional label for the element
- `length`: float = 0.9 - length of the shower stall (in meters)
- `thickness`: float = 0.9 - thickness of the shower stall (in meters)

**Note:** Height is fixed at 2.1m; rendered with alpha blending (glass).

### Bathtub
Bathtub.

**YAML type:** `bathtub`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the fixture
- `length`: float = 1.7 - length of the bathtub (in meters)
- `thickness`: float = 0.8 - thickness of the bathtub (in meters)
- `height`: float = 0.6 - height of the bathtub (in meters)
- `color`: str = 'black' - color to use for drawing the fixture
- `label`: str | None = None - optional label for the element
- `depth`: float | None = None - depth of the cavity in 3D (in meters), measured down from the top; must be greater than 0 and smaller than the height; default 0.8 of the height
- `vessel_wall_thickness`: float | None = None - thickness of the walls around the cavity in 3D (in meters); must be greater than 0 and smaller than half of min(length, thickness); default 0.1 of min(length, thickness)

See [Vessel elements](#vessel-elements-hollow-3d-shape) for the 3D shape and the `inside_*` textures.

### Basin
Bathroom basin/sink.

**YAML type:** `basin`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the fixture
- `height`: float = 0.85 - height of the basin (in meters)
- `color`: str = 'black' - color to use for drawing the fixture
- `label`: str | None = None - optional label for the element
- `depth`: float | None = None - depth of the cavity in 3D (in meters), measured down from the top; must be greater than 0 and smaller than the height; default 0.8 of the height
- `vessel_wall_thickness`: float | None = None - thickness of the walls around the cavity in 3D (in meters); must be greater than 0 and smaller than half of min(length, thickness); default 0.1 of min(length, thickness)

**Note:** Dimensions are fixed at length=0.6m, thickness=0.5m. See [Vessel elements](#vessel-elements-hollow-3d-shape) for the 3D shape and the `inside_*` textures.

### Toilet
Toilet.

**YAML type:** `toilet`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the fixture
- `color`: str = 'black' - color to use for drawing the fixture
- `label`: str | None = None - optional label for the element
- `depth`: float | None = None - depth of the cavity in 3D (in meters), measured down from the top; must be greater than 0 and smaller than the height; default 0.8 of the height
- `vessel_wall_thickness`: float | None = None - thickness of the walls around the cavity in 3D (in meters); must be greater than 0 and smaller than half of min(length, thickness); default 0.1 of min(length, thickness)

**Note:** Dimensions are fixed at length=0.4m (width), thickness=0.7m (depth, front to back), height=0.5m. See [Vessel elements](#vessel-elements-hollow-3d-shape) for the 3D shape and the `inside_*` textures.

---

## Furniture - General

### Desk
Desk with standard dimensions.

**YAML type:** `desk`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the desk
- `length`: float = 1.4 - length of the desk (in meters)
- `thickness`: float = 0.65 - thickness of the desk (in meters)
- `color`: str = 'brown' - color to use for drawing the desk
- `label`: str | None = None - optional label for the element

**Note:** Height is fixed at 0.75m.

### DiningTable
Dining table with configurable dimensions.

**YAML type:** `dining_table`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `length`: float - length of the table (in meters)
- `thickness`: float - width of the table (in meters)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the table
- `color`: str = 'brown' - color to use for drawing the table
- `label`: str | None = None - optional label for the element

**Note:** Height is fixed at 0.75m.

### Chair
Chair with standard dimensions.

**YAML type:** `chair`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the chair
- `color`: str = 'darkgray' - color to use for drawing the chair
- `label`: str | None = None - optional label for the element

**Note:** Dimensions are fixed at 0.45m × 0.45m, height 0.9m.

### Sofa
N-element sofa with configurable number of seats.

**YAML type:** `sofa`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `num_seats`: int - number of seats in the sofa (1, 2, 3, etc.)
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the sofa
- `color`: str = 'darkslateblue' - color to use for drawing the sofa
- `label`: str | None = None - optional label for the element

**Note:** Each seat is 0.8m wide; total length = num_seats × 0.8m; depth is fixed at 0.9m; height 0.85m.

---

## Furniture - Decorations

### FishTank
Fish tank / aquarium.

**YAML type:** `fish_tank`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of anchor point (in meters); bottom left point is anchor point if `orientation_angle == 0`
- `orientation_angle`: float = 0 - angle (in degrees) that specifies orientation of the fish tank
- `length`: float = 0.6 - length of the fish tank (in meters)
- `thickness`: float = 0.3 - depth of the fish tank (in meters)
- `v_anchor`: float = 0.6 - vertical anchor (in meters above floor)
- `color`: str = 'blue' - color to use for drawing the fish tank
- `label`: str | None = None - optional label for the element

**Note:** Height is fixed at 0.5m; rendered with alpha blending (glass).

---

## Devices

### GenericTank
Generic cylindrical water tank, drawn as a circle.

**YAML type:** `generic_tank`

**Parameters:**
- `anchor_point`: tuple[float, float] - coordinates of the tank center (in meters)
- `diameter`: float = 0.6 - diameter of the tank (in meters)
- `height`: float = 1.32 - height of the tank (in meters); 0.6 × 1.32 gives about 150 liters
- `v_anchor`: float = 0.05 - vertical anchor (in meters above floor)
- `color`: str = '#7B7060' - color to use for drawing the tank
- `label`: str | None = None - optional label for the element

**Note:** When `label` is set, it is rendered at the center, rotated 45°, followed by the dimensions as `Ø<diameter>x<height>cm`.

---

## External Models - Common

These elements use pre-made 3D models (OBJ/glTF) for 3D export; the 2D drawing is still procedural. The model folder is named after the class `_registry_key`, which is the YAML type without the `model_` prefix (e.g. `model_armchair` → `armchair/`). Folders are searched in this order: `models/`, `models/local/`, `models/models_3rd_party/`, `models/stubs/` (1×1×1 m placeholder cubes). See [models/README.md](../models/README.md).

All elements listed here have `_requires_external_model = True`: if no model is found, the script stops with `FileNotFoundError`. Dimensions come from the model's `model.transform.json`. Passing `width`, `length` or `height` raises `TypeError`, unless the element takes that parameter itself (noted per element).

**Common parameters** (from `ExternalModelElement`):
- `anchor_point`: tuple[float, float] - (x, y) position in meters
- `orientation_angle`: float = 0 - rotation in degrees
- `color`: str | None = None - 2D drawing color (furniture ignores it and uses a hardcoded color)
- `label`: str | None = None - optional label for the element
- `id`: str | None = None - explicit ID; generated when omitted
- `v_anchor`: float | None = None - 3D elevation of the base (meters); default depends on the element's vertical level
- `models_dir`: str | None = None - base model directory to search instead of the package `models/` (the same subdirectories are searched inside it)
- `textures`: dict | None = None - the doors, windows, glass panels/slopes and the fence gate only: look of the model's two parts, `frame` and `panel` (the glass, wood panel or chain-link mesh); see [textures of external models](#textures-external-models-frame-and-panel). Furniture and vegetation models take no `textures`

**Note:** Some elements also set `secondary_normalization` (scale/rotation/translation) and `secondary_anchor_offset` internally to resize or flip the model. These are not YAML parameters.

---

## External Models - Windows and Doors

### Fixed-size windows
Windows drawn in 2D like the standard [Window](#window), with a fixed-size external model in 3D. Default `v_anchor` = 1.00 m (sill height).

| YAML type | Class | Size W×L×H (m) |
|---|---|---|
| `model_window_140x120` | Window140x120 | 1.40 × 1.40 × 1.20 |
| `model_window_90x120` | Window90x120 | 0.90 × 0.90 × 1.20 |
| `model_window_double_160x120` | WindowDouble160x120 | 1.60 × 1.60 × 1.20 |
| `model_window_double_160x140` | WindowDouble160x140 | 1.60 × 1.60 × 1.40 |

**Parameters:** the common parameters (including `textures` with the faces `frame` and `panel`, the glass), plus:
- `overall_thickness`: float - total window/wall depth (meters), used for 2D drawing
- `single_line_thickness`: float = -1 - glazing line thickness in 2D; defaults to `overall_thickness / 10` if ≤ 0
- `color`: str = 'black' - 2D drawing color

### WindowSingleAny
**YAML type:** `model_window_single_any`

Single-pane window that scales its 1.40 × 1.20 m model to any size. Takes the same parameters as the fixed-size windows, plus:
- `length`: float = 1.4 - window width along the wall (meters)
- `height`: float = 1.2 - window height (meters)

### BalconyDoor
**YAML type:** `model_balcony_door`

Drawn in 2D like a [Door](#door). In 3D it uses a fixed 0.9 × 2.1 m model (frame, solid lower panel, glazed upper panel). The model is not resized to `doorway_width`. Its door-swing animation comes from `Door3D`. Default `v_anchor` = 0.02 m.

**Parameters:** the common parameters, plus:
- `doorway_width`: float - doorway width including both frame sides (meters, 2D)
- `door_width`: float - clear door width (meters, 2D)
- `thickness`: float - door/wall thickness (meters)
- `door_orientation_in_doorway`: float = 0.5 - share of the frame width (`doorway_width - door_width`) on the left side
- `to_the_right`: bool = False - door opens to the right
- `color`: str = 'black' - 2D drawing color
- `hinges_point`: float = 0.95 - relative hinge depth along the thickness (0-1)
- `opening_outside`: bool = False - door opens outward
- `door_type`: str = 'hinged' - `'hinged'`, `'sliding'` or `'garage'` (2D drawing and 3D animation; `'garage'` assumes the 2.1 m model height)
- `animation_gain`: float = 1.0 - multiplier of the 3D opening motion, as in [Door](#door)
- `textures`: dict | None = None - look of the model's `frame` and `panel` (the glass, or the wood panel of the solid doors; for the balcony doors both the wood and the glass), see [textures of external models](#textures-external-models-frame-and-panel)

### Door variants
These take the same parameters as BalconyDoor. Only the 3D model is different.

| YAML type | Class | Size W×L×H (m) | Model |
|---|---|---|---|
| `model_window_door` | WindowDoor | 0.90 × 0.90 × 2.10 | single full-height glass wing |
| `model_solid_door_1` | SolidDoor1 | 0.90 × 0.90 × 2.10 | solid full-height panel |
| `model_solid_door_2` | SolidDoor2 | 0.90 × 0.90 × 2.10 | solid panel (second model) |
| `glass_door` | GlassDoor | 0.90 × 0.90 × 2.10 | glass wing with aluminium frame (see [Glass Structures](#glass-structures)) |
| `fence_gate` | FenceGate | 0.90 × 0.90 × 1.80 | garden gate: round bars like `fence_post` with chain-link mesh like `fence`; on the default layer (see the [landscaping guide](landscaping-guide.md#fencegate)) |

### WindowDoorDouble
**YAML type:** `model_window_door_double`

Double glass door: one 1.80 × 2.10 m model with a centre bar. In 2D it draws two hinged wings, each half of `doorway_width`/`door_width`. The left wing is hinged on the left and the right wing on the right. When `opening_outside` is False, the model is rotated 180° and offset by `thickness × 2/3`. Otherwise it is offset by `thickness / 3`.

**Parameters:** same as BalconyDoor. `to_the_right` is accepted but has no effect on the 2D wings, which are always symmetric.

---

## External Models - Furniture

Furniture uses only the common parameters. The `color` parameter is ignored because the 2D outline uses a fixed color. When `orientation_angle == 0`, the anchor is the bottom-left corner of the footprint. The default `v_anchor` is 0. Sizes come from `models/models_3rd_party/<key>/model.transform.json`. Only 1×1×1 stubs are in the repository, so these sizes apply only when the 3rd-party models are installed.

| YAML type | Class | Size W×L×H (m) | Description |
|---|---|---|---|
| `model_wooden_chair` | WoodenChair | 0.50 × 0.50 × 0.85 | wooden chair |
| `model_sofa_model` | SofaModel | 0.49 × 1.368 × 0.489 | loveseat; long axis along Y at 0° |
| `model_master_bed` | MasterBed | 1.749 × 2.257 × 1.19 | king-size bed; anchor at the foot of the bed |
| `model_armchair` | Armchair | 0.776 × 0.825 × 0.747 | bergère / club armchair |
| `model_chair_20` | Chair20 | 0.661 × 0.687 × 1.295 | high-back dining chair |
| `model_chaise_longue_1` | ChaiseLongue1 | 0.783 × 1.649 × 0.808 | chaise longue; long axis along Y at 0° |
| `model_desk_1` | Desk1 | 2.059 × 0.971 × 1.095 | desk with upper hutch |
| `model_sofa_22` | Sofa22 | 2.835 × 0.904 × 0.702 | 3-seat sofa |
| `model_sofa_23` | Sofa23 | 2.003 × 0.903 × 0.702 | 2-seat sofa |
| `model_stool_7` | Stool7 | 0.297 × 0.297 × 0.670 | bar / counter stool |
| `model_table_01` | Table01 | 4.123 × 1.671 × 0.854 | large dining / conference table |
| `model_well` | Well | 1.0 × 1.0 × 1.0 | garden well (2D: square with circle) |

---

## External Models - Vegetation

Trees and shrubs drawn in 2D like circular vegetation (`anchor_point` is the centre). The 3D model is scaled to `diameter`/`height` and rotated randomly around the vertical axis. Values not given are resolved from `species` (see species database), then from the defaults below. Default `v_anchor` = 0.01 m.

### LeafyTree
**YAML type:** `model_leafy_tree` (model: 4.4 × 4.4 × 7.4 m)

**Parameters:**
- `anchor_point`: tuple[float, float] - centre of the crown
- `diameter`: float | None = None - crown diameter; fallback 4.0
- `height`: float | None = None - tree height; fallback 10.0
- `trunk_diameter`: float | None = None - fallback 0.3
- `color`: str | None = None - crown color; fallback '#228B22'
- `trunk_color`: str | None = None - fallback '#654321'
- `species`: str | None = None - species name used to fill the unset values
- `bloom_season_start` / `bloom_season_end`: str | None = None - bloom period
- `bloom_color`: str | None = None - bloom color
- `label`, `id`, `v_anchor`, `models_dir` - as in the common parameters

### LeafyShrub1
**YAML type:** `model_leafy_shrub_1` (model: 2 × 2 × 5 m)

**Parameters:** same as LeafyTree, without `trunk_diameter`/`trunk_color`. The fallbacks are `diameter` 2.0, `height` 2.0 and `color` '#228B22'.

---

## Composite Elements

A composite element creates several child elements and draws each of them. Its ID is the given `id`, or is generated from the class name and `label`. Model-based composites (`composite_model_*`) forward `v_anchor` and `models_dir` to every child.

### Composite_WindowDoorDouble
**YAML type:** `composite_model_window_door_double`

Two `WindowDoor` elements placed side by side. Each child gets half of `doorway_width` and `door_width`. The left wing is hinged on the left (`door_orientation_in_doorway` = 1) and the right wing on the right (`door_orientation_in_doorway` = 0).

**Parameters:**
- `anchor_point`: tuple[float, float] - left frame corner
- `doorway_width`: float - total doorway width (meters)
- `door_width`: float - total clear opening width (meters)
- `thickness`: float - door/wall thickness (meters)
- `orientation_angle`: float = 0 - rotation in degrees
- `to_the_right`: bool = False - accepted but not used
- `color`: str = 'black' - 2D drawing color
- `hinges_point`: float = 0.95 - relative hinge depth (0-1)
- `opening_outside`: bool = False - wings open outward
- `label`: str | None = None - passed to both wings
- `textures`: dict | None = None - passed to both wings (`frame` / `panel`)
- `animation_gain`: float = 1.0 - passed to both wings, as in [Door](#door)

### Composite_FenceGateDouble
**YAML type:** `composite_fence_gate_double`

Two [`fence_gate`](landscaping-guide.md#fencegate) leaves side by side, built exactly like `Composite_WindowDoorDouble` (same parameters and halving of `doorway_width` / `door_width`; the left leaf hinged on the left, the right one on the right). On the default layer, like `fence`.

### Composite_WindowDouble
**YAML type:** `composite_model_window_double`

Two `WindowSingleAny` windows side by side, each `length / 2` wide.

**Parameters:**
- `anchor_point`: tuple[float, float] - bottom-left corner
- `overall_thickness`: float - window/wall depth (meters)
- `single_line_thickness`: float = -1 - see fixed-size windows
- `length`: float = 1.4 - total width (meters)
- `height`: float = 1.2 - window height (meters)
- `orientation_angle`: float = 0
- `color`: str = 'black'
- `label`: str | None = None - passed to both windows

### Composite_GlassDoor
**YAML type:** `composite_glass_door`

An `AluFrame` (outer frame) with a `SolidGlassDoor` leaf inside it. The frame and the leaf move together in 3D: the frame gets the leaf's animation (swing around the leaf's hinge, slide or fold, as set by `door_type`) and the same activation point, so both open by the same amount. The leaf is trimmed by a 0.005 m margin on every side and sits at depth `hinges_depth × (thickness − 0.01)` in the wall, where `hinges_depth` = `hinges_point`, or `1 − hinges_point` when opening outside. The label is shown only on the frame.

**Parameters:**
- `anchor_point`: tuple[float, float] - bottom-left of the frame
- `doorway_width`: float - total frame width (meters)
- `door_width`: float - glass leaf opening width (meters); side bars are `(doorway_width − door_width) / 2`
- `thickness`: float - frame/wall depth (meters)
- `height`: float = 2.1 - frame height (meters)
- `orientation_angle`: float = 0
- `to_the_right`: bool = False - leaf swings to the right
- `color`: str = 'black' - 2D door-arc color
- `hinges_point`: float = 0.95 - hinge depth fraction (0 = front, 1 = back)
- `opening_outside`: bool = False - leaf opens outward
- `door_type`: str = 'hinged' - type of the glass leaf, passed to `SolidGlassDoor`: `'hinged'`, `'sliding'` or `'garage'` (see [Door](#door))
- `animation_gain`: float = 1.0 - multiplier of the 3D opening motion of the leaf, as in [Door](#door); the frame follows it
- `label`: str | None = None
- `v_anchor`: float | None = None - 3D base of the frame; default 0.02
- `textures`: dict | None = None - per-face textures and lighting of the glass leaf (see [textures](#textures-per-face-textures-box-elements)); the frame is an external model and is not affected

---

## Glass Structures

Elements for winter gardens and conservatories. Example: `examples/glass_structures/glass_demo.yml`.

### GlassDoor
**YAML type:** `glass_door`

A full-height glass door with an aluminium frame. It is identical to `WindowDoor` (same parameters as [BalconyDoor](#balconydoor)) and only uses the `glass_door` model (0.9 × 0.9 × 2.1 m).

### GlassPanel
**YAML type:** `glass_panel`

A static glass wall panel with an aluminium frame, placed like a Wall. The base model (1 × 2.1 × 0.08 m) is scaled to `length` × `height` × `thickness`. In 2D it is drawn as a semi-transparent rectangle. Default `v_anchor` = 0.01 m.

**Parameters:**
- `anchor_point`: tuple[float, float] - bottom-left corner of the panel
- `length`: float - panel width along the wall (meters)
- `thickness`: float - frame depth (meters)
- `height`: float | None = None - panel height; default 2.5
- `orientation_angle`: float = 0
- `color`: str = '#C8E8F4' - 2D fill color
- `label`: str | None = None
- `v_anchor`: float | None = None
- `textures`: dict | None = None - look of the `frame` and the `panel` (glass), see [textures of external models](#textures-external-models-frame-and-panel)

**Note:** `id` is accepted; any other parameter (e.g. `models_dir`) raises a `TypeError`.

### AluFrame
**YAML type:** `alu_frame`

An aluminium frame without glass (four perimeter bars). It takes the same parameters as GlassPanel (`color` default '#C8E8F4') and uses the `alu_frame` model. In 2D it is drawn as a grey rectangle with a white hollow interior.

### GlassSlope
**YAML type:** `glass_slope`

A tilted glass roof slope with an aluminium frame, configured like `SingleSlopeRoof`. The low eave runs along plan-z = 0 at `v_anchor`, and the high eave along plan-z = `z_size` at `v_anchor + height`. The flat 1 × 1 m model is scaled and tilted. In 2D it is drawn as a dashed footprint, with a dotted line for the extension.

**Parameters:**
- `anchor_point`: tuple[float, float] - bottom-left corner of the footprint
- `size`: tuple[float, float] - (x_size, z_size) in meters
- `height`: float | None = None - rise from low to high eave; default 1.5
- `v_anchor`: float | None = None - 3D height of the low eave; default 2.70
- `orientation_angle`: float = 0
- `extension`: float = 0 - extends the low-eave edge outward (meters)
- `color`: str = '#C8E8F4' - 2D outline color
- `label`: str | None = None - drawn only when set

**Note:** Like GlassPanel, `id` is accepted and any other parameter raises a `TypeError`.

### SolidGlassDoor
**YAML type:** `solid_glass_door`

A frameless glass door (procedural, no external model). It is drawn like [Door](#door) and exported in 3D as a thin glass box.

**Parameters:** same as Door, except:
- `thickness`: float = 0.01 - glass panel depth
- `color`: str = '#C8E8F4'
- `wing_thickness`: float | None = None - as in Door: a glass panel thinner than `thickness` (e.g. `thickness: 0.1`, `wing_thickness: 0.01`)

### Greenhouse
**YAML type:** `greenhouse`

A glass greenhouse (procedural): four glass walls with a gable glass roof. In 2D it is drawn as a translucent rectangle with a ~1 m panel grid and a ridge line along the longer side. Example: `examples/landscaping/structures_demo.yml`.

**Parameters:**
- `anchor_point`: tuple[float, float] - bottom-left corner of the footprint
- `size`: tuple[float, float] - (x_size, z_size) in meters
- `height`: float | None = None - wall height; default 2.0
- `roof_height`: float = 1.2 - extra height from wall top to ridge
- `color`: str = '#D3D3D3' - 2D fill color
- `orientation_angle`: float = 0
- `label`: str | None = None
- `v_anchor`: float | None = None - 3D base; default 0.01 (ground level)

**Note:** Any other parameter raises a `TypeError`.

---

## Common Parameter Notes

### Coordinate System
- All coordinates are in **meters**
- `anchor_point` is the **bottom-left corner** (when `orientation_angle == 0`) for rectangular/surface elements and the **center** for circular elements
- In 2D the Y-axis points upward and the X-axis points right
- In 3D (glTF) plan X → X, plan Y → Z, and `v_anchor`/`height` are along the vertical Y-axis

### Orientation
- `orientation_angle` is measured in **degrees**
- Positive angles rotate **counterclockwise** around the anchor point
- 0° = horizontal (pointing right), 90° = vertical (pointing up)

### Labels and IDs
- Every element accepts an explicit `id`; when omitted, a unique one is generated: `<label>_<number>` if a `label` is given, otherwise `<lowercase_type>_<number>`
- Elements accept only the parameters listed for them; any other parameter raises a `TypeError`
- `label` is optional and user-defined for identification
- Both can be displayed on the floor plan if configured in options

### Colors
- Colors can be any matplotlib-compatible color string
- Common values: 'black', 'grey', 'brown', 'blue', 'darkgray', 'darkslateblue'
- Also supports hex colors (e.g., '#FF5733') and RGB tuples
- `color: invisible` hides the element in 2D; with the `show_invisible` option it is drawn in red instead

### Variables and Expressions
- Top-level `vars:` (legacy name: `constants:`) define variables; `group`/`room` containers may define their own `vars` that override global ones
- Numeric parameters (`anchor_point`, `length`, `thickness`, `width`, `size`, `height`, `v_anchor`, `diameter`, `radius`, `orientation_angle`, `doorway_width`, `door_width`, `overall_thickness`, `first_point`, `second_point`, `extension`, `extension_a`, `extension_b`, `roof_thickness`, `inner_height`, `descr_length`, `description_line_angle`, `animation_gain`) accept a variable name or an arithmetic expression, e.g. `length: room_w - 2 * wall_t`
- String parameters (`color`, `label`, `species`, `trunk_color`, `bloom_color`, `bloom_season_start`, `bloom_season_end`, `material`, `text`) accept `{var}` references, e.g. `color: {wall_clr}` or `label: "shrub ({gat_1})"`; an unknown variable raises an error
- A reference may add a Python format spec after a colon, e.g. `text: "area {area:.2f} m²"` (2 decimals), `{n:03d}` (zero-padded), `{x:.0f}`; unquoted `text: {area:.1f}` works too. A spec that does not fit the value (e.g. `.2f` on a text variable) raises an error naming the variable
- String variables are not substituted inside arithmetic expressions
- Inside `textures`, numeric keys (`scale_relative`, `scale_meters`, `shininess`, `opacity`, colour components) accept variables and expressions, and `texture` accepts `{var}` references

### Layer
- Every element (not `group` / `room`) accepts an optional `layer`: the layer it belongs to, a built-in one or any custom name; without it the element type's default layer is used. See [Floor Plan Layers](#floor-plan-layers)

### Container Integration
- `Room` and `Group` are containers; child `anchor_point` values are relative to the container's own `anchor_point`
- `Room` validates that exactly 4 child walls have `room_edge=True` forming an axis-aligned rectangle; `Group` has no such requirement
- Containers can be nested: a `group` or `room` may contain another `group` or `room` as a child element
- `room_id` is set automatically on walls owned by a `Room`

### Options
- Per-element-type drawing options come from top-level `default_options`; a floor plan's `options` section overrides them for that floor plan only
- The same sections set the default `v_anchor` / `height` of walls, floors and ceilings (`options.Wall`, `options.Floor`, `options.Ceiling`), see [vertical defaults](#defaults-from-the-options)

---

## Vertical Positioning (v_anchor and height)

Every element has a `v_anchor` and a `height` attribute. They control 2D drawing order and the element's vertical placement and size in the 3D (glTF) export.

**Not every element accepts them as YAML parameters.** Many elements (e.g. `desk`, `chair`, `sofa`, `toilet`, `shower`, `fridge`, `lawn`, `garden_path`, `ground`, `switch`, `power_outlet`, lamps, annotations) always use the defaults from their `VertInfo*` mixin / class; passing `v_anchor` or `height` to them raises an "unexpected keyword argument" error.

| Accepts | Element types |
|---------|---------------|
| `v_anchor` and `height` | `wall`, `wallnd`, `window`, `door`, `floor`, `ceiling`, roofs (`gable_roof`, `hipped_roof`, `single_slope_roof`, hipped-octant parts), `half_gable_end`, `half_gable_end_glass`, `glass_panel`, `glass_slope`, `alu_frame`, `deck`, `surface`, `greenhouse`, `generic_storage`, `storage40`, `storage60`, `generic_tank` |
| `v_anchor` only | `fish_tank`, `tv`, external `model_*` elements (their height is fixed by the model; passing `height` raises an error) |
| `height` only | `basin`, `bathtub`, `fence`, `fence_post`, `fountain`, `hedge`, `retaining_wall`, `shrub`, `tree`, `raised_bed`, `garden_house`, `model_leafy_tree`, `model_leafy_shrub_1`, `model_window_single_any` |

### Defaults from the options

Walls, floors and ceilings usually share one `v_anchor` and `height` for a whole storey. Set them once, in `default_options.<Type>` for the project or in a floor plan's `options.<Type>` for that floor plan, instead of on every element:

```yaml
vars:
  wall_height: 2.8

default_options:
  Wall:                        # `wall` and `wallnd`; `WallND` may override for those alone
    height: wall_height
  Ceiling:
    v_anchor: wall_height      # slab resting on the walls
    height: 0.25
  Floor:
    height: 0.05

floor_plans:
  - title: {text: Attic, font_size: 18}
    options:
      Wall: {height: wall_height - 0.5}
      Ceiling: {v_anchor: wall_height - 0.5}
    elements: ...
```

Precedence, per element and per key: the element's own `v_anchor` / `height` → the floor plan's `options.<Type>` → `default_options.<Type>` → the class default from the tables below. The values may be numbers or expressions of the project's `vars`; anything else (an unknown variable, a string) is an error naming the key, e.g. `floor_plans[1].options.Wall.height: expected a number`. The options apply to `wall`, `wallnd`, `floor` and `ceiling` only; on other types these keys are ignored like any unknown option. Example: `examples/3d_visualization/vertical_defaults_demo.yml`.

### v_anchor (Vertical Anchor)

**Type:** `float | None`  
**Default:** Element-specific (see table below)  
**Unit:** meters

- **3D placement**: the element's base is placed at Y = `v_anchor` (relative to the floor plan's own `v_anchor`)
- **Rendering order**: in 2D, elements with higher `v_anchor` are drawn on top (it is used directly as the matplotlib z-order)
- **Automatic offsetting**: each element instance gets `0.0001 × instance_number` added to its base `v_anchor` (the counter is global across all elements), giving a deterministic draw order; elements defined first in YAML are drawn first (behind) within the same level. The offset is part of `v_anchor` and therefore also shifts the 3D position slightly.

**Default levels (`VertInfo*` mixins in `elements/vertical_levels.py`):**

| Mixin | v_anchor | Mixin default height | Element types |
|-------|----------|----------------------|---------------|
| `VertInfoLvlGround` | -0.10 | 0.09 | `ground` |
| `VertInfoLvl00` | -0.01 | – | `lawn`, `garden_path` |
| `VertInfoFloors` | 0.00 | 0.02 | `floor` |
| `VertInfoLvl01` | 0.01 | – | walls, `fence`, `fence_post`, `retaining_wall`, `hedge`, `shrub`, `tree`, `deck`, `surface`, `greenhouse`, `gazebo`, pools, `fountain`, `glass_panel`, `alu_frame` |
| `VertInfoDoor` | 0.02 | 2.1 | `door`, `glass_door`, `solid_glass_door`, `model_balcony_door`, `model_window_door(_double)`, `model_solid_door_1/2`, `fence_gate` |
| `VertInfoLvl03` | 0.03 | – | furniture, appliances, bathroom fixtures, beds, `tabletop`, `fish_tank`, `generic_tank` |
| `VertInfoLvl04` | 0.04 | – | `generic_storage`, `storage40`, `storage60`, `tv` |
| `VertInfoOutlets` | 0.30 | 0.08 | `power_outlet` |
| `VertInfoWindows` | 1.00 | 1.4 | `window`, fixed `model_window_*` |
| `VertInfoSwitches` | 1.20 | 0.08 | (defined, currently unused) |
| `VertInfoWallLamps` | 2.00 | 0.3 | `wall_lamp` |
| `VertInfoCeilingSurface` | 2.69 | 0.01 | `ceiling` |
| `VertInfoCeiling` | 2.70 | 0.07 | `ceiling_lamp` |
| `VertInfoRoof` | 2.70 | 2.5 | roofs and roof parts, `glass_slope` |
| `VertInfoAnnotations` | 3.50 | 0.0 | `dimension_arrow`, `text_box` |
| *(none)* | 0.00 | 0.0 | `switch`, `line`, `polygon`, `circle`, cables, `led_strip`, `pond`, `pergola`, `raised_bed`, `garden_house`, containers, external `model_*` furniture/trees |

Each mixin also defines a small 3D size expansion/shrink (`_get_3d_expansion`) used to avoid z-fighting, e.g. furniture shrinks slightly, doors/windows/outlets protrude slightly from walls.

**YAML Example:**
```yaml
elements:
  - type: desk
    anchor_point: [2.0, 3.0]
    # Fixed v_anchor 0.03 (furniture level), height 0.75

  - type: generic_storage
    anchor_point: [4.0, 3.0]
    orientation_angle: 0
    length: 0.8
    thickness: 0.4
    v_anchor: 1.6   # wall-hung cabinet
    height: 0.6
```

### height

**Type:** `float | None`  
**Default:** Element-specific (see table below)  
**Unit:** meters

The physical height of the element. It is not used for 2D drawing; in the 3D export it is the vertical extent of the generated geometry. Class-level defaults override the mixin defaults above.

**Default Heights by Element Type:**

| Element Type | Default Height (m) |
|--------------|-------------------|
| **Structural** | |
| `wall`, `wallnd` | 2.7 |
| `window` | 1.4 |
| `door` and door models | 2.1 |
| `floor` / `ceiling` | 0.02 / 0.01 |
| roofs, roof parts | 2.5 |
| `glass_panel`, `alu_frame` / `glass_slope` | 2.5 / 1.5 |
| **Furniture** | |
| `desk`, `dining_table`, `tabletop` | 0.75 |
| `chair` / `sofa` | 0.9 / 0.85 |
| `single_bed`, `double_bed` | 0.5 |
| `generic_storage`, `storage40`, `storage60` | 2.0 |
| `tv` | derived from its diagonal (16:9) |
| **Appliances** | |
| `fridge`, `freezer` | 1.8 |
| `washing_machine`, `dryer`, `stovetop` | 0.85 |
| `dishwasher` | 0.72 |
| `single_sink`, `double_sink` | 0.9 |
| `generic_tank` | 1.32 |
| **Bathroom** | |
| `toilet` | 0.5 |
| `shower` | 2.1 |
| `bathtub` / `basin` | 0.6 / 0.85 (constructor parameter defaults) |
| **Landscaping** | |
| `ground` | 0.09 |
| `lawn` / `garden_path` / `deck` | 0.0 / 0.02 / 0.015 |
| `surface` | 0.30 |
| `fence`, `fence_post`, `hedge` | 1.8 |
| `retaining_wall`, `fountain` | 1.0 |
| `rect_pool` | 1.4 |
| `gazebo` / `greenhouse` | 2.5 / 2.0 |
| **Symbols and lighting** | |
| `power_outlet`, `switch`, `wall_lamp`, `ceiling_lamp` | 0.0 |
| `dimension_arrow`, `text_box` | 0.0 |
| **External models** (`model_*`) | from model metadata, fixed |

---

## 3D Visualization Parameters

The 3D model is exported only when `project.visualisation_dir` is set: each floor plan goes to its own folder `<visualisation_dir>/<name>/` with `<name>.gltf` (and `.bin`), its textures in `textures/` and a `camera.json` viewer file. `<name>` is the floor-plan title with spaces and `/` replaced by `_` (`floor_plan_<index>` without a title); floor-plan names must be unique. A floor plan with a [`layers.3d`](#floor-plan-layers) section exports only the elements of those layers; one with `export_3d: false` is not exported.

### Textures and Materials

- Materials are resolved **per element type** (registry key), not per element, from `models/procedural/<type>/<type>.mtl`
- Its `map_Kd` names the texture, searched next to the `.mtl` first and then in the common `textures/` folder
- The `.mtl` also sets material properties:
  - `Kd` → base color (black `Kd` with a `map_Kd` texture is treated as white)
  - `Ns` → roughness = `1 − min(Ns / 100, 1)` (default roughness 0.8)
  - `Ks` → glTF specular extension
  - `d` / `Tr` < 0.99 → alpha and `alphaMode: BLEND`
- Without an `.mtl` there is no texture and the base color is a built-in default (light grey; `wall` near white, `door` brown, `window` light blue)
- `window`, fixed window models, `shower` and `fish_tank` always use `alphaMode: BLEND`
- Box elements can override texture, scale and lighting per face and per element with [`textures`](#textures-per-face-textures-box-elements); the `.mtl` is then only the fallback
- The door and window models do the same for their two parts, `frame` and `panel`, see [textures of external models](#textures-external-models-frame-and-panel)

### textures (Per-Face Textures, box elements)

Box elements (all types whose 3D shape is a box: `wall`, `wallnd`, `window`, `door`, `solid_glass_door`, `floor`, `ceiling`, the furniture boxes, `fish_tank`, `ground`, `deck`, `surface`, `garden_path`, `lawn`, `hedge`, `fence`, `retaining_wall`, `pergola`, `raised_bed`, `garden_house`, `rect_pool`, `oval_pool`, …) accept a `textures` structure that sets texture, scale and lighting per face. `composite_glass_door` passes it to its glass leaf. Without `textures` an element looks as defined by its `.mtl`.

#### Half gable ends

`half_gable_end` and `half_gable_end_glass` accept `textures` too. They have no `left` face (the wall is 0 high at its anchor); `front` and `back` are the triangles, `right` the rectangle under the ridge and `top` the slope. `sides` applies to `front`, `back` and `right`. The texture on `top` follows the slope: with `scale_meters` it repeats along the true length of the slope.

#### Roofs (per-face textures)

All roof elements (`gable_roof`, `hipped_roof`, `single_slope_roof` and the four octant types) accept `textures` with these faces:

| Face | Part of the roof |
|------|------------------|
| slopes of the type | the outer surface (seen from above): `gable_roof` `slope_side_a`, `slope_side_b`; `hipped_roof` `slope_front`, `slope_back`, `slope_left`, `slope_right`; `single_slope_roof` and octants `slope` |
| `underside` | the inner surface (the ceiling seen from inside) |
| `edges` | the strips that close the shell along its open edges (eaves, verges, cut edges of octants) |

Groups: `slopes` = all slopes of the type; `default` = all faces. Order: slope → `slopes` → `default` → class default → `.mtl`; `underside` and `edges` → `default` → class default → `.mtl`. A face the type does not have (e.g. `slope_front` on a `gable_roof`) and `extras` are errors. The class default is `{default: {scale_meters: 3.0}}` (3 m tiles), so a roof without `textures` looks as defined by its `.mtl`.

**Gable roof sides.** `slope_side_a` is the slope that `extension_a` extends, `slope_side_b` the one `extension_b` extends. With the ridge along local X (`orientation_angle` set, or `x_size >= z_size`):

| `orientation_angle` | `slope_side_a` faces | `slope_side_b` faces |
|---------------------|----------------------|----------------------|
| 0 | down (−y): the front slope | up (+y): the back slope |
| 90 | right (+x) | left (−x) |
| 180 | up (+y) | down (−y) |
| 270 | left (−x) | right (+x) |

In general `slope_side_a` faces the plan direction `orientation_angle − 90°` (counter-clockwise from +x). With the ridge along local Z (no `orientation_angle` and `x_size < z_size`), `slope_side_a` faces left (−x), `slope_side_b` right (+x).

**Hipped roof slopes** are named by the direction they face at `orientation_angle: 0` (`slope_front` down / −y, `slope_back` up / +y, `slope_left` −x, `slope_right` +x), for trapezoids and hip triangles alike, and turn with the element.

**Texture orientation and scale.** On every face the image is upright: its bottom edge on the eave line of the roof without extensions (the lowest point of the plane, but not below `v_anchor`, or `v_anchor + roof_thickness` for the slopes), its vertical axis up the slope, not mirrored seen from outside. An eave extension continues the texture below that line, so an extended and a non-extended roof side by side show aligned textures. `scale_meters` repeats along the true length of the slope, and coplanar pieces (e.g. two octants of one pyramid face) line up. `scale_relative: r` stretches each plane of a face over its bounding rectangle, r times per axis.

```yaml
- type: gable_roof
  anchor_point: [40, 44]
  size: [10, 6]
  orientation_angle: 0
  textures:
    slope_side_b: {texture: plain_named/gray-dark-gray-driveway.jpg, scale_meters: 1.0}
    underside:    {texture: wood/wood93.jpg, scale_meters: 1.0}
    edges:        {texture: null, diffuse: [0.15, 0.15, 0.15]}
```

#### Circular elements (per-face textures)

The circular elements (`generic_tank`, `fence_post`, `gazebo`, `fountain`, `tree`, `shrub`) are cylinders in 3D and accept `textures` with these faces:

| Face | Part of the cylinder |
|------|----------------------|
| `top` | the upper cap |
| `bottom` | the lower cap |
| `side` | the round side |

`default` covers all three; there are no groups and no `extras`. Order: face → `default` → class default → `.mtl`. The class default is `{default: {scale_meters: 1.0}}` (1 m tiles), so a circular element without `textures` looks as before.

The caps are textured as seen from above, over the circle's bounding square (diameter × diameter). The side is wrapped around the cylinder in one piece: U runs along the circumference, V up the side (circumference × height), with no seam. `scale_meters: m` gives one image per m metres; `scale_relative: r` repeats the image r times per axis of the face (e.g. `side: {scale_relative: 1.0}` wraps one image once around the side).

```yaml
- type: generic_tank
  anchor_point: [2, 3]
  textures:
    default: {texture: surface/white-grayish-plain.jpg, shininess: 4}
    side:    {texture: wood/wood93.jpg, scale_meters: 0.5}
    bottom:  {texture: null, diffuse: [0.2, 0.2, 0.2]}
```

#### Vessel elements (hollow 3D shape)

`bathtub`, `basin`, `toilet`, `single_sink`, `double_sink` and `rect_pool` are drawn in 2D as before, but in 3D their box has a rectangular cavity open at the top: `depth` deep (default 0.8 of the height) with walls `vessel_wall_thickness` thick (default 0.1 of min(length, thickness)). Their faces:

| Face | Position |
|------|----------|
| `front`, `back`, `left`, `right`, `bottom` | outside of the box, as for any box |
| `top` | the rim around the opening |
| `inside_front` / `inside_back` | cavity walls parallel to `front` / `back` (extra faces) |
| `inside_left` / `inside_right` | cavity walls parallel to `left` / `right` (extra faces) |
| `inside_bottom` | bottom of the cavity (extra face) |

The cavity faces are set under `extras` and fall back to `default`, the class default and the `.mtl` like any extra face. All normals point out of the material (into the cavity for the `inside_*` faces), so the faces are visible with back-face culling.

```yaml
- type: bathtub
  anchor_point: [0.5, 0.5]
  depth: 0.45
  vessel_wall_thickness: 0.08
  textures:
    sides: {texture: plain_named/beige-stone-path.jpg, scale_meters: 0.5}
    extras:
      inside_bottom: {diffuse: [0.9, 0.95, 1.0]}
```

**Faces** are named in the element's own frame (as with `orientation_angle = 0`; X along `length`, Z along `thickness`) and rotate with it:

| Face | Position | In the 2D plan (angle 0) |
|------|----------|--------------------------|
| `front` | z = 0 (anchor side of the thickness) | lower edge |
| `back` | z = thickness | upper edge |
| `left` | x = 0 (anchor end of the length) | left edge |
| `right` | x = length | right edge |
| `top` / `bottom` | top / bottom face | — |

**Keys of `textures`:**
- `default` – all faces (including extra faces)
- `sides` – `front`, `back`, `left`, `right`
- `front`, `back`, `left`, `right`, `top`, `bottom` – one face
- `extras` – faces with free names, read by elements whose geometry has more faces. `wall` / `wallnd` read `inside_left`, `inside_right` (jambs at the start / end of an opening), `inside_top` (head) and `inside_bottom` (sill; for doors the strip at floor level); all openings of a wall share them. [Vessel elements](#vessel-elements-hollow-3d-shape) read `inside_front`, `inside_back`, `inside_left`, `inside_right` and `inside_bottom` (the cavity). Names an element does not read are ignored.

**Keys of each entry** (all optional):

| Key | Value | Meaning |
|-----|-------|---------|
| `texture` | file name or `null` | texture, searched relative to the project's YAML files (the main config's folder, then the folders of its `reusable_elements` files, e.g. `../tekstury/glass.jpg`), then next to the element type's `.mtl`, then in `textures/`; `null` = colour only |
| `scale_relative` | float > 0 | texture repeats along each face axis: `1` = stretched once, `2` = 2 × 2 tiles, regardless of the face size |
| `scale_meters` | float > 0 | size of one texture tile in metres |
| `diffuse` | [r, g, b], 0–1 | base colour (multiplies the texture), as `Kd` |
| `specular` | [r, g, b], ≥ 0 | specular colour, as `Ks` |
| `shininess` | float ≥ 0 | specular exponent, as `Ns` (roughness = `1 − min(Ns / 100, 1)`) |
| `opacity` | 0–1 | 1 = opaque; < 0.99 enables blending, as `d` |
| `double_sided` | `true` / `false` | `true` = the face is visible from both sides (glTF `doubleSided`); default `false`: back faces are culled. No `.mtl` equivalent |

An entry may set only one of `scale_relative` / `scale_meters`. Unknown keys or faces, wrong values and an `extras` name equal to a face or group name raise `ValueError`.

**Resolution** (per face and property, the first level that sets it wins):

```
box face:    face entry    → sides (vertical faces) → default → class default → .mtl → built-in
extra face:  extras.<name>                          → default → class default → .mtl → built-in
```

Explicit `texture: null` counts as set. The scale is one property: the most specific level that sets either scale key wins. Built-in values when nothing is set: stretched (one texture per face), no texture, colour from the `.mtl` or the built-in default, roughness 0.8, opacity 1, single-sided.

**Class defaults** (same effect as the former fixed `texture_scale`):

| Element | Class default |
|---------|---------------|
| `window` | `default: {scale_meters: 0.2}` |
| `ground` | `default: {scale_meters: 0.5}` |
| `deck` | `default: {scale_meters: 0.6}` |
| `surface` | `default: {scale_meters: 1.0}` |
| `garden_path` | `default: {scale_meters: 1.5}` |

**UVs:** a face of `w × h` metres gets UVs `0…r` × `0…r` (stretched / `scale_relative: r`) or `0…w/m` × `0…h/m` (`scale_meters: m`). On walls with openings the front/back faces and reveals use wall coordinates: position / wall size × `r`, or position in metres / `m`, so tiling is continuous across the wall and its reveals.

Each group of faces with the same look becomes one glTF primitive with its own material; faces and elements with the same look share materials.

**YAML Example:**
```yaml
elements:
  # Wall: tiled brick outside, plaster inside, own reveals for embedded openings
  - type: wall
    anchor_point: [0, 0]
    orientation_angle: 0
    length: 5.0
    thickness: 0.3
    textures:
      default:
        texture: plain_named/light-gray-wall.jpg
      front:
        texture: plain_named/gray-brown-patio.jpg
        scale_meters: 0.5
      back:
        texture: surface/white-grayish-plain.jpg
      extras:
        inside_bottom: {texture: paving/small-pebbles.jpg, scale_meters: 0.3}

  # Cabinet: oak, separate top, untextured bottom
  - type: generic_storage
    anchor_point: [0.5, 2.6]
    length: 1.2
    thickness: 0.6
    textures:
      default: {texture: wood/pear_wood.jpg, scale_relative: 2}
      sides:   {diffuse: [0.9, 0.85, 0.8]}
      top:     {texture: plain_named/brown-wood-table.jpg, scale_meters: 0.3, shininess: 80}
      bottom:  {texture: null, diffuse: [0.3, 0.3, 0.3]}
```

See `examples/3d_visualization/face_textures_demo.yml` for a complete project.

### textures (External models: frame and panel)

The external door and window models (`model_balcony_door`, `model_window_door`, `model_window_door_double`, `model_solid_door_1/2`, `glass_door`, `fence_gate`, the fixed-size windows, `model_window_single_any`, `glass_panel`, `alu_frame`, `glass_slope`, and the composites built from them) accept the same `textures` structure with two faces: `frame` and `panel`, the part inside the frame (glass, the wood panel of the solid doors, the chain-link mesh of the gate; for the balcony doors `panel` covers the wood panel and the glass). `default` applies to both; there are no groups and no `extras`.

```yaml
- type: model_window_door
  anchor_point: [3.8, 4]
  doorway_width: 1.0
  door_width: 0.9
  thickness: 0.3
  textures:
    frame: {texture: wood/wood93.jpg, scale_relative: 2}
    panel: {opacity: 0.3, diffuse: [0.85, 0.95, 1.0]}
```

- Each part is resolved like a face of a box: the element's entry → `default` → the class default → that part's material in the model's `.mtl` → built-in. So `texture: null`, `diffuse`, `specular`, `shininess`, `opacity` (falls back to the glass's `d`) and `double_sided` work as for boxes.
- The model's own UVs are kept: one image per face of a part, stretched, as the models look today. `scale_relative: r` repeats the image `r` times along each axis of every face (for the fence gate's mesh, whose UVs are already tiled, it multiplies the tiling). `scale_meters` is not supported (the models are stretched to the element's size by a transform, so a tile in metres is not well-defined) and raises an error.
- Without `textures` the model's `.mtl` materials are used unchanged. Elements with the same look share one mesh.
- Only OBJ models: `textures` on a GLB/DAE/3DS model raises an error at export.

### texture_scale (Texture Tiling, non-box elements)

**Type:** `float | None`  
**Unit:** meters (size of one texture tile)

Box elements use [`textures`](#textures-per-face-textures-box-elements) instead. `texture_scale` remains only for geometry that is not a box:

- Sloped/roof geometry uses per-face planar UVs divided by `texture_scale` (1.0 if unset); roofs use a fixed 3.0
- External `model_*` elements do not take `texture_scale`; the door and window models take [`textures`](#textures-external-models-frame-and-panel) instead
- Texture must be seamless/tileable for good results

---

## Floor Plan v_anchor (3D Elevation)

Each entry in `floor_plans:` accepts an optional top-level `v_anchor` key that sets the
**Y-axis elevation (metres)** of the entire floor plan in the exported 3D model (glTF).
It has no effect on 2D rendering.

**Type:** `float`  
**Default:** `0.0` (ground level)  
**Unit:** metres

### How it works

When `v_anchor` is non-zero the exporter wraps all geometry from that floor plan in a
single glTF node called `"floor_level"` with `translation: [0, v_anchor, 0]`.  All
element nodes become children of this wrapper, so no element coordinates need to change —
only the root transform shifts on Y.

### YAML example — multi-storey building

```yaml
floor_plans:
  - title: parter
    v_anchor: 0.0     # ground floor (default, can be omitted)
    layout: ...
    elements: ...

  - title: pietro
    v_anchor: 3.0     # first floor, 3 m above ground floor
    layout: ...
    elements: ...

  - title: poddasze
    v_anchor: 6.0     # second floor / attic
    layout: ...
    elements: ...
```

### Notes

- `v_anchor: 0.0` (or omitting the key) produces no wrapper node.
- Each floor plan is a separate glTF in its own folder (`<visualisation_dir>/<name>/`); load the files of several floor plans together to see the storeys stacked.
- The value is independent of the element-level `v_anchor`: element-level `v_anchor` positions an element within its floor plan (and sets its 2D draw order); this key positions the whole floor plan on the Y axis in 3D.
- Element `v_anchor` values are therefore relative to the floor plan origin. A `ceiling` at `v_anchor: 2.69` in a floor plan with `v_anchor: 3.0` appears at Y = 5.69 m in the merged 3D scene.

---

## Floor Plan Layers

Each entry in `floor_plans:` accepts an optional `layers` mapping with a `2d` and/or a `3d` section. `2d` lists the layers drawn, each with optional 2D modifiers; `3d` lists the layers exported to the glTF. A missing section (or no `layers` at all) means everything, without restyling. `layers` without `2d` and `3d`, an empty section or any other key raises `ValueError`.

```yaml
floor_plans:
  - title: {text: "Electric", font_size: 14}
    inherited_elements: [house]
    layers:
      2d:
        construction: {force_color: grey, alpha: 0.3}
        electric: {z_order: 1, force_color: red}
        furniture:                      # no modifiers
      3d: [construction, electric]
```

2D modifiers of a `2d` entry:
- `z_order`: int = 0 - 0 to 8; higher layers are drawn on top, within one value elements keep their `v_anchor` order; texts of all layers are drawn above everything (level 9)
- `force_color`: colour | None = None - colour for all lines, edges, fills and texts of the layer; white and transparent colours are kept
- `alpha`: float = 1.0 - 0 to 1, multiplies the opacity of the layer

A floor plan also accepts `export_3d`: bool = true; `false` skips its 3D export. And `disabled`: bool = false; `true` leaves the floor plan out of the run entirely (no elements are built, no 2D image or PDF page, no 3D export, nothing in the report), with the message `Floor plan '<name>' disabled in floor plan options`. Handy while working on one floor plan of a large project.

Built-in layers: `construction`, `furniture`, `vegetation`, `electric`, `water`, `roof`, `default`. Each element type has one of them as default; the `layer` parameter of an element overrides it. In 3D, a wall gets openings from the doors and windows exported with it, whatever their layer. Details and the default layer of each element type: [docs/features/layers.md](features/layers.md).

