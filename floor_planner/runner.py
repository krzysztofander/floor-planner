"""
Run a floor plan project from its YAML config (used by the CLI and the test suite).

"""


import copy
import json
from dataclasses import dataclass, field
from pathlib import Path
from collections import defaultdict


from floor_planner import elements
from floor_planner.elements.foundation.group import construct_element
from floor_planner.floor_plan import FloorPlan
from floor_planner.includes import YamlLoader
from floor_planner.layers import BUILTIN_LAYERS, parse_layers, pop_layer
from floor_planner.project import Project
from floor_planner.markdown_report import generate_elements_report
from floor_planner.options import VERTICAL_DEFAULT_OPTIONS
from floor_planner.state import reset_global_state
from floor_planner.variables import validate_constants, resolve_constants, resolve_element_params

def load_reusable_elements(reusable_elements_config: dict, config_dir: Path,
                           loader: YamlLoader | None = None) -> tuple[dict, dict]:
    """
    Load reusable elements from configuration, including external files.

    Each entry in *reusable_elements_config* can be:

    * a **string** — path to an external YAML file.  The file may be either:
      - a plain **list** of element definitions (original format), or
      - a **dict** with optional keys ``group_templates`` (a dict of template
        definitions) and ``elements`` (a list of element definitions).
    * a **list** — inline element definitions (original format).

    :param reusable_elements_config:
        reusable_elements section from main config
    :param config_dir:
        directory containing the main config file (for resolving relative paths)
    :param loader:
        loader of the project run (expands includes in the external files);
        a new one when None
    :return:
        tuple (elements_dict, extra_templates_dict) where
        *elements_dict* maps set names to their element lists and
        *extra_templates_dict* collects any ``group_templates`` sections found
        inside the loaded files (ready to be merged into the global template registry)
    """
    if not reusable_elements_config:
        return {}, {}

    loaded_elements = {}
    extra_templates: dict = {}
    loader = loader or YamlLoader()

    for set_name, content in reusable_elements_config.items():
        if isinstance(content, str):
            # It's a file reference - load the external file
            file_path = config_dir / content

            if not file_path.exists():
                raise FileNotFoundError(f"Reusable elements file not found: {file_path}")

            print(f"Loading reusable elements '{set_name}' from {content}")

            external_content = loader.load(file_path)

            if isinstance(external_content, list):
                # Original plain-list format
                loaded_elements[set_name] = external_content
            elif isinstance(external_content, dict):
                # Extended dict format: optional 'group_templates' + 'elements'
                file_templates = external_content.get('group_templates', {})
                if file_templates:
                    extra_templates.update(file_templates)
                element_list = external_content.get('elements', [])
                if not isinstance(element_list, list):
                    raise ValueError(
                        f"'elements' key in '{content}' must be a list, "
                        f"got {type(element_list).__name__}"
                    )
                loaded_elements[set_name] = element_list
            else:
                raise ValueError(
                    f"External reusable elements file '{content}' must contain a list "
                    f"or a dict with 'elements'/'group_templates' keys, "
                    f"got {type(external_content).__name__}"
                )

        elif isinstance(content, list):
            # It's an inline definition - use as-is
            loaded_elements[set_name] = content
        else:
            raise ValueError(
                f"Reusable element set '{set_name}' must be either a list of elements "
                f"or a string (file path), got {type(content).__name__}"
            )

    return loaded_elements, extra_templates


def _write_camera_json(
        camera_settings: dict | None,
        default_layout: dict,
        output_dir: Path,
) -> None:
    """
    Write camera.json with the initial camera position and look-at target for
    the 3D viewer.

    Defaults are derived from ``default_layout`` so the camera is placed just
    outside (south of) the floor plan, centred horizontally, at eye height,
    looking straight into the scene.

    :param camera_settings:
        Optional dict from YAML ``project.visualisation_camera``.  Recognised
        keys: ``location`` and ``look_at``, each a 3-element ``[x, y, z]`` list.
    :param default_layout:
        The ``default_layout`` section of the YAML (used to compute defaults).
    :param output_dir:
        Destination directory (``visualisation_dir``).  File is written as
        ``<output_dir>/camera.json``.
    """
    blc = default_layout.get('bottom_left_corner', [0, 0])
    trc = default_layout.get('top_right_corner', [10, 10])

    # Default: centred horizontally, eye height, 2 m south of the bottom edge
    default_loc = [
        (blc[0] + trc[0]) / 2.0,   # X: horizontal midpoint of floor plan
        1.6,                         # Y: standing eye height (metres)
        float(blc[1]) - 2.0,        # Z: 2 m south of bottom_left_corner.y
    ]
    # look_at: same position but Z = 0 (camera looks straight along Z axis)
    default_lat = [default_loc[0], default_loc[1], 0.0]

    def _to_xyz(raw, fallback: list) -> list:
        """Accept [x,y,z] list or {x:,y:,z:} dict; fall back to *fallback*."""
        if isinstance(raw, (list, tuple)) and len(raw) >= 3:
            return [float(raw[0]), float(raw[1]), float(raw[2])]
        if isinstance(raw, dict):
            return [
                float(raw.get('x', fallback[0])),
                float(raw.get('y', fallback[1])),
                float(raw.get('z', fallback[2])),
            ]
        return list(map(float, fallback))

    cam = camera_settings or {}
    location = _to_xyz(cam.get('location', default_loc), default_loc)
    look_at  = _to_xyz(cam.get('look_at',  default_lat), default_lat)

    camera_data = {
        # -------------------------------------------------------------------
        # _notes is for tooling / AI agents integrating this into a 3D player.
        # It is safe to ignore at runtime.
        # -------------------------------------------------------------------
        "_notes": {
            "description": (
                "Initial camera configuration for the 3D floor plan viewer. "
                "Auto-generated by the floor_planner tool from the "
                "'visualisation_camera' key in the project: YAML section."
            ),
            "coordinate_system": (
                "Right-handed, Y-up. "
                "X = East  (floor plan horizontal, matches YAML anchor_point[0]). "
                "Y = Up    (vertical; 1.6 m = standing eye height). "
                "Z = South (floor plan vertical, matches -YAML anchor_point[1]). "
                "All values are in metres."
            ),
            "how_to_use": (
                "On scene load: position the camera eye at 'location', then orient "
                "it so the camera looks toward 'look_at'. "
                "Both are world-space coordinates in metres. "
                "A simple implementation: "
                "camera.position = location; camera.lookAt(look_at)."
            ),
            "yaml_override_syntax": (
                "To customise, add to the project: section of your YAML config:\n"
                "  visualisation_camera:\n"
                "    location: [x, y, z]   # camera eye position in metres\n"
                "    look_at:  [x, y, z]   # point the camera looks at"
            ),
            "default_logic": (
                "location.x = (bottom_left_corner.x + top_right_corner.x) / 2  [horizontal centre]. "
                "location.y = 1.6  [eye height]. "
                "location.z = bottom_left_corner.y - 2  [2 m south of layout]. "
                "look_at = same x/y as location, z = 0  [looking straight into scene]."
            ),
        },
        "location": location,
        "look_at":  look_at,
        "bottom_left_corner":  list(map(float, blc)),
        "top_right_corner":    list(map(float, trc)),
        "grid_major_step":     float(default_layout.get('grid_major_step', 1)),
        "grid_minor_step":     float(default_layout.get('grid_minor_step', 0.1)),
    }

    out_path = output_dir / 'camera.json'
    with open(out_path, 'w', encoding='utf-8') as fh:
        json.dump(camera_data, fh, indent=2, ensure_ascii=False)
    print(f"  ✓ Written: camera.json")


def _resolve_vertical_defaults(options: dict, global_vars: dict, where: str) -> dict:
    """
    Resolve the ``v_anchor`` / ``height`` options (defaults of walls, floors and
    ceilings) with the global vars: ``options.Wall.height: wall_height + 0.1``.
    Each must come out as a number; anything else is an error naming the key.
    """
    resolved = {}
    for element_type, type_options in options.items():
        if not isinstance(type_options, dict):
            resolved[element_type] = type_options
            continue
        resolved[element_type] = dict(type_options)
        for name in VERTICAL_DEFAULT_OPTIONS:
            if name not in type_options:
                continue
            value = resolve_constants(type_options[name], global_vars)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{where}.{element_type}.{name}: expected a number (or an expression of the "
                                 f"vars), got {type_options[name]!r}")
            resolved[element_type][name] = float(value)
    return resolved


def _warn_unused_layers(floor_plan: FloorPlan, index: int) -> None:
    """Warn about listed layers that are not built-in and that no element of the floor plan uses (typos)."""
    used = {element.get_layer() for element in floor_plan.elements}
    for section, names in (('2d', floor_plan.layers.layers_2d), ('3d', floor_plan.layers.layers_3d)):
        for name in names or ():
            if name not in BUILTIN_LAYERS and name not in used:
                print(f"WARNING: floor_plans[{index}].layers.{section}: no element is on layer {name!r} "
                      f"(built-in layers: {', '.join(BUILTIN_LAYERS)})")


@dataclass
class RunResult:
    """Files and objects produced by ``run_project``."""

    project: Project
    png_files: list[Path] = field(default_factory=list)
    gltf_files: list[Path] = field(default_factory=list)
    pdf_file: Path | None = None
    report_file: Path | None = None


def run_project(config_path: str | Path, *, dpi: float | None = None) -> RunResult:
    """
    Run a floor plan project: build the floor plans from the YAML config, render
    them (PDF / PNG), export 3D (glTF) and write the elements report.

    Outputs are written relative to the config file, as configured in its
    ``project`` section. Process-wide state is reset first, so several projects
    can run in one process. Errors are raised (``FloorPlannerError`` for fatal
    problems in the input or assets).

    :param config_path:
        path to the project's YAML config
    :param dpi:
        optional override of ``project.dpi`` for rendered output
        (the test suite renders at 100 dpi)
    :return:
        RunResult with the project and the written files
    """
    config_path = Path(config_path)
    config_dir = config_path.parent

    # Includes (element entries with `type: <file>.yml`) are expanded on loading
    loader = YamlLoader()
    settings = loader.load(config_path)

    # Reset process-wide state (element counter, IDs, options, templates, figures)
    reset_global_state()

    # Load global vars (check both 'vars' and 'constants' for backwards compatibility)
    global_vars = settings.get('vars', settings.get('constants', {}))

    # Load default options (hierarchical structure)
    default_options = settings.get('default_options', {})

    # Remove element types with None values (from commented-out YAML properties)
    cleaned_options = {}
    for element_type, options in default_options.items():
        if options is not None and isinstance(options, dict):
            cleaned_options[element_type] = options
    default_options = _resolve_vertical_defaults(cleaned_options, global_vars, 'default_options')

    # Set default options globally
    elements.set_element_options(default_options)

    elements_registry = elements.create_elements_registry()

    # Load and register group templates (raw dicts, not instantiated).
    # Templates from the main config come first; templates found inside
    # reusable element files and included files are merged in afterwards
    # (file templates win on name collision so that a dedicated file can
    # override a global default).
    config_templates = settings.get('group_templates', {})

    # Load reusable elements (including external files).
    # Also collects any group_templates sections embedded in those files.
    reusable_elements, file_templates = load_reusable_elements(
        settings.get('reusable_elements', {}),
        config_dir,
        loader,
    )

    # Merge: config-level templates first, file-level templates override
    elements.Group.register_templates({**config_templates, **file_templates, **loader.group_templates})

    # Track all elements for report
    all_elements = []
    # Track elements by ID for room creation
    elements_by_id = {}

    def _add_element(element_params, elements_registry, floor_plan, all_elements, elements_by_id, global_vars):
        """
        Add a single element (or container) to the floor plan.

        Container classes (those with IS_CONTAINER = True, e.g. Group and Room)
        are created via their create_from_params() classmethod.  All other
        element types are instantiated directly after variable resolution.
        """
        element_params = copy.deepcopy(element_params)
        element_type = element_params.get('type')
        element_class = elements_registry.get(element_type)
        if element_class is None:
            raise ValueError(f"Unknown element type: {element_type!r}")

        if getattr(element_class, 'IS_CONTAINER', False):
            container = element_class.create_from_params(
                element_params, elements_registry, floor_plan,
                all_elements, elements_by_id, global_vars
            )
            floor_plan.add_element(container)
            all_elements.append(container)
            elements_by_id[container.get_id()] = container
        else:
            element_params.pop('type')
            layer = pop_layer(element_params, element_type)
            element_params = resolve_element_params(element_params, global_vars)
            element = construct_element(element_class, element_type, element_params)
            element.set_layer(layer)
            floor_plan.add_element(element)
            all_elements.append(element)
            elements_by_id[element.get_id()] = element

    floor_plans = []
    floor_plan_layouts = []
    for floor_plan_index, floor_plan_params in enumerate(settings['floor_plans']):
        # `disabled: true` leaves the floor plan out of the run: no elements, no 2D, no 3D
        disabled = floor_plan_params.get('disabled', False)
        if not isinstance(disabled, bool):
            raise ValueError(f"floor_plans[{floor_plan_index}].disabled: expected true or false, got {disabled!r}")
        if disabled:
            title = (floor_plan_params.get('title') or {}).get('text')
            print(f"Floor plan {title or f'floor_plan_{floor_plan_index}'!r} disabled in floor plan options")
            continue

        # Merge floor plan options with defaults (floor plan options override defaults)
        floor_plan_options = floor_plan_params.get('options', {})
        if floor_plan_options:
            floor_plan_options = _resolve_vertical_defaults(floor_plan_options, global_vars,
                                                            f'floor_plans[{floor_plan_index}].options')
            # Create a merged options dict
            merged_options = copy.deepcopy(default_options)
            for element_type, type_options in floor_plan_options.items():
                # Skip if type_options is None (all properties commented out in YAML)
                if type_options is None or not isinstance(type_options, dict):
                    continue
                # Ensure element_type exists in merged_options as a dict
                if element_type not in merged_options or not isinstance(merged_options.get(element_type), dict):
                    merged_options[element_type] = {}
                merged_options[element_type].update(type_options)
            # Apply merged options for this floor plan
            elements.set_element_options(merged_options)
        else:
            # Use default options
            elements.set_element_options(default_options)

        # A floor plan's layout overrides single keys of default_layout (e.g. only scale_denominator)
        floor_plan_layout = floor_plan_params.get('layout') or {}
        if not isinstance(floor_plan_layout, dict):
            raise ValueError(f"floor_plans[{floor_plan_index}].layout: expected a mapping, got {floor_plan_layout!r}")
        layout_params = {**(settings.get('default_layout') or {}), **floor_plan_layout}
        floor_plan = FloorPlan(**layout_params)
        floor_plan.v_anchor = float(floor_plan_params.get('v_anchor', 0.0))
        floor_plan.layers = parse_layers(floor_plan_params.get('layers'),
                                         f"floor_plans[{floor_plan_index}].layers")
        export_3d = floor_plan_params.get('export_3d', True)
        if not isinstance(export_3d, bool):
            raise ValueError(f"floor_plans[{floor_plan_index}].export_3d: expected true or false, got {export_3d!r}")
        floor_plan.export_3d = export_3d
        if export_3d:
            floor_plan_layouts.append(layout_params)
        title_params = floor_plan_params.get('title')
        if title_params:
            floor_plan.add_title(**title_params)
        for set_name in floor_plan_params.get('inherited_elements', []):
            for element_params in reusable_elements.get(set_name, []):
                _add_element(element_params, elements_registry, floor_plan, all_elements, elements_by_id, global_vars)
        for element_params in floor_plan_params.get('elements', []):
            _add_element(element_params, elements_registry, floor_plan, all_elements, elements_by_id, global_vars)
        _warn_unused_layers(floor_plan, floor_plan_index)
        floor_plan.draw_elements()

        # Draw report if specified
        report_params = floor_plan_params.get('report')
        if report_params:
            # Resolve anchor_point with constants if needed
            anchor_point = report_params.get('anchor_point', [0, 0])
            if isinstance(anchor_point, list):
                # Resolve constants in anchor_point
                anchor_point = resolve_constants(anchor_point, global_vars)

            floor_plan.draw_report(
                anchor_point=anchor_point,
                areas=report_params.get('areas', False),
                total_area=report_params.get('total_area', False),
                notes=report_params.get('notes', None),
                fontsize=report_params.get('fontsize', 11),
                roof_areas=report_params.get('roof_areas', False),
            )

        floor_plans.append(floor_plan)

    # Handle visualisation_dir option
    visualisation_dir = settings['project'].get('visualisation_dir')
    vis_dir_resolved = None
    if visualisation_dir is not None:
        vis_dir_path = config_dir / visualisation_dir
        if not vis_dir_path.exists():
            vis_dir_path.mkdir(parents=True, exist_ok=True)
            print(f"Created visualisation directory: {vis_dir_path}")
        vis_dir_resolved = str(vis_dir_path)

    project_dpi = dpi if dpi is not None else settings['project']['dpi']
    # Textures named in YAML are searched relative to the config, then to the
    # reusable element files, then to the included files
    yaml_dirs = [config_dir.resolve()]
    file_dirs = [(config_dir / content).parent for content in settings.get('reusable_elements', {}).values()
                 if isinstance(content, str)]
    for file_dir in [*file_dirs, *(path.parent for path in loader.included_files)]:
        file_dir = file_dir.resolve()
        if file_dir not in yaml_dirs:
            yaml_dirs.append(file_dir)
    project = Project(floor_plans, project_dpi, vis_dir_resolved, yaml_dirs)
    result = RunResult(project=project)
    pdf_path = settings['project'].get('pdf_file')
    if pdf_path is not None:
        pdf_path = config_dir / pdf_path
        result.pdf_file = project.render_to_pdf(str(pdf_path))
    png_path = settings['project'].get('png_dir')
    if png_path is not None:
        png_path = config_dir / png_path
        result.png_files = project.render_to_png(str(png_path))
    
    # Export 3D formats if visualisation_dir is set
    if vis_dir_resolved:
        result.gltf_files = project.export_to_gltf()  # glTF 2.0 (modern, feature-rich)

        # Write camera.json with initial viewer position next to each floor plan's glTF
        # (floor_plan_layouts has the layouts of the exported floor plans, in the same order)
        for gltf_file, layout in zip(result.gltf_files, floor_plan_layouts, strict=True):
            _write_camera_json(settings['project'].get('visualisation_camera'), layout, gltf_file.parent)

    # Generate elements report
    report_path = config_path.with_suffix(".md")
    generate_elements_report(all_elements, str(report_path))
    print(f"Elements report generated: {report_path}")
    result.report_file = report_path

    return result
