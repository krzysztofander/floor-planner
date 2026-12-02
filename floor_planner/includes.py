"""
Include YAML files into other YAML files.

An element entry whose ``type`` is a path to a YAML file (ending ``.yml`` or
``.yaml``) is replaced by the elements of that file, in place::

    elements:
      - type: wall
        ...
      - type: rooms/kitchen.yml          # relative to this file's folder
      - type: /abs/path/dimensions.yml   # or absolute

Includes are expanded when a file is loaded, before any variable is resolved,
so they work in every element list (floor plans, groups, rooms, repeated
groups, group templates, reusable element files) and the included elements
use the variables visible where they land.

The included file is either a list of elements, or a mapping with
``elements`` (a list) and optionally ``group_templates`` (registered like the
templates of reusable element files).  Included files may include other files.
The same file can be included any number of times; a file that includes
itself, directly or through other files, is an error.  The include entry has
no other keys: to give the included elements variables, an offset or a
repetition, put the include in a ``group``.

Variables can be included too: ``vars`` (global, of a group, a room or a
template) may be a list of variable files and mappings, merged in order::

    vars:
      - common/dimensions.yml     # name: value mapping (or a list of the same form)
      - wall_t: 0.25              # local values: may override and use the file's

A later entry wins; an overridden variable keeps its position, so variables
computed from it use the new value.  ``vars: file.yml`` is short for a list
with one file.  A variable file may also be written as a ``vars:`` section.
A file redefining a variable set by an earlier entry prints a warning (an
override by the parent's own mapping is silent).  The values are taken as
written: global vars stay unevaluated, as without the include.

Parameters can be included into any mapping (an element, a group, a room, the
settings) with the ``include`` key: a file name or a list of them::

    - type: gable_roof
      size: [8, 6]
      include: common/roof_style.yml    # textures, inner_height, color, ...

The file holds a mapping of parameters; they are defaults: the mapping's own
keys win, and so does a later file over an earlier one.  Nested mappings (e.g.
``textures``) are merged key by key; lists and other values are replaced,
except ``vars``, which are merged like a ``vars`` list (the file's first).
The values are taken as written and resolved where they land.  A parameter
file may itself use ``include`` (and the other includes), relative to its folder.

Macros are named sets of parameters defined in a group, a room or a group
template (``macros``) and used with the ``macro`` key (a name or a list)::

    - type: group
      macros:
        roof: {v_anchor: wall_h, height: roof_h}
        flat_ceiling: {macro: roof, inner_height: 0}   # a macro may use macros
      elements:
        - type: gable_roof
          macro: [roof, flat_ceiling]

A macro is visible in its container and everything inside (also in the
container's own ``macro``); an inner container's macro of the same name
overrides it.  Macros are not global and do not reach group templates used
inside the container (a template has only its own macros).  A macro body may
use the macros visible where it is defined: outer ones and those defined
before it in the section.  ``macros`` may be a list of macro files and
mappings, merged like ``vars`` (later wins, a file redefining a name warns).
Precedence on one mapping: ``include`` files, then macros, then its own keys.

A container may force macros on its elements with ``force_macros``: the
named macros (visible ones) are added to every element inside, with an
optional filter on element types::

    - type: room
      macros:
        sciana: {color: orange, room_edge: true}
        wymiar: {font_size: 8}
      force_macros:
        sciana: [wall, wallnd]      # only these types
        wymiar: dimension_arrow
        common:                     # no types: every element

Forced macros reach everything inside the container, also elements of nested
containers and of element includes, but never the containers themselves and
not the elements of a group template used inside (``from_template``).  An
inner container adds its own.  Precedence on an element: ``include`` files,
then forced macros (outer first), then its ``macro``, then its own keys.

Author: Krzysztof Bartczak
"""

import copy
from dataclasses import dataclass, field
from pathlib import Path

import yaml

INCLUDE_SUFFIXES = ('.yml', '.yaml')
VARS_KEYS = ('vars', 'constants')
PARAMS_KEY = 'include'
MACRO_KEY = 'macro'
MACROS_KEY = 'macros'
FORCED_KEY = 'force_macros'
TEMPLATES_KEY = 'group_templates'
CONTAINER_TYPES = ('group', 'room')


def _is_yaml_name(value) -> bool:
    return isinstance(value, str) and value.strip().lower().endswith(INCLUDE_SUFFIXES)


def _as_list(value) -> list:
    return [] if value is None else value if isinstance(value, list) else [value]


def _merge_params(base: dict, own: dict) -> dict:
    """``base`` updated with ``own``: nested mappings merge key by key, vars lists concatenate."""
    merged = dict(base)
    for key, value in own.items():
        if key in merged and key in VARS_KEYS:
            merged[key] = [*_as_list(merged[key]), *_as_list(value)]
        elif isinstance(merged.get(key), dict) and isinstance(value, dict):
            merged[key] = _merge_params(merged[key], value)
        else:
            merged[key] = value
    return merged


@dataclass(frozen=True)
class _Scope:
    """The macros visible at a node and the forced macros in effect there."""

    macros: dict = field(default_factory=dict)        # name -> expanded body
    forced: tuple = ()                                # (name, body, element types or None)

    def with_macros(self, macros: dict) -> '_Scope':
        return _Scope(macros, self.forced)


def is_include(entry) -> bool:
    """True when ``entry`` is an include: an element entry whose ``type`` names a YAML file."""
    return isinstance(entry, dict) and _is_yaml_name(entry.get('type'))


class YamlLoader:
    """
    Load YAML files and expand their includes.

    One loader serves one project run: it parses each file once, and collects
    the files it included (``included_files``, for texture lookup) and the
    ``group_templates`` found in them (``group_templates``).
    """

    def __init__(self):
        self._parsed: dict[Path, object] = {}
        self.included_files: list[Path] = []
        self.group_templates: dict = {}

    def load(self, path: str | Path):
        """Load the YAML file ``path`` and return its content with all includes expanded."""
        path = Path(path).resolve()
        return self._expand(self._read(path), path.parent, (path,), _Scope())

    # ------------------------------------------------------------------

    def _read(self, path: Path):
        if path not in self._parsed:
            with open(path, encoding='utf-8') as yaml_file:
                self._parsed[path] = yaml.load(yaml_file, Loader=yaml.FullLoader)
        return copy.deepcopy(self._parsed[path])

    def _expand(self, node, base_dir: Path, chain: tuple[Path, ...], scope: _Scope,
                template: bool = False, elements: bool = False):
        """
        Return ``node`` with all includes and macros expanded.

        ``scope`` holds the macros visible at ``node`` and the forced macros in
        effect; ``template`` marks a group template definition (which may define
        macros); ``elements`` marks an element list (whose elements get the
        forced macros).
        """
        if isinstance(node, dict):
            node, inner = self._prepare(node, base_dir, chain, scope, template)
            return self._expand_mapping(node, base_dir, chain, inner)
        if isinstance(node, list):
            expanded = []
            for entry in node:
                if not isinstance(entry, dict):
                    expanded.append(self._expand(entry, base_dir, chain, scope))
                    continue
                entry, inner = self._prepare(entry, base_dir, chain, scope, element=elements)
                if is_include(entry):
                    expanded.extend(self._include(entry, base_dir, chain, scope))
                else:
                    expanded.append(self._expand_mapping(entry, base_dir, chain, inner))
            return expanded
        return node

    def _expand_mapping(self, node: dict, base_dir: Path, chain: tuple[Path, ...], scope: _Scope) -> dict:
        """The values of the prepared mapping ``node`` expanded; its macro sections dropped."""
        expanded = {}
        for key, value in node.items():
            if key in (MACROS_KEY, FORCED_KEY):
                continue
            if key in VARS_KEYS and isinstance(value, (str, list)):
                expanded[key] = self._vars(value, base_dir, chain)
            elif key == TEMPLATES_KEY and isinstance(value, dict):
                # Templates are global: only their own macros, not those around the definition
                expanded[key] = {name: self._expand(body, base_dir, chain, _Scope(), template=True)
                                 for name, body in value.items()}
            else:
                expanded[key] = self._expand(value, base_dir, chain, scope, elements=(key == 'elements'))
        return expanded

    @staticmethod
    def _where(node: dict, chain: tuple[Path, ...]) -> str:
        what = ' '.join(str(part) for part in (node.get('type'), node.get('label')) if part is not None)
        return f"{what or 'mapping'} in {chain[-1]}"

    def _prepare(self, node: dict, base_dir: Path, chain: tuple[Path, ...], scope: _Scope,
                 template: bool = False, element: bool = False) -> tuple[dict, dict]:
        """
        Merge into ``node`` the parameters of its ``include`` files, the forced
        macros (when ``node`` is an ``element`` of an element list) and its
        ``macro`` uses.

        Returns the merged mapping (its own keys first; precedence: files, then
        forced macros, then macros, then its own keys) and the macro scope
        inside it (``scope`` plus its own ``macros`` and ``force_macros``).
        """
        where = self._where(node, chain)
        if PARAMS_KEY not in node:          # else `type` may come from the file: checked below
            self._check_sections_place(node, node, template, where)
        if MACROS_KEY in node:
            scope = self._define_macros(node[MACROS_KEY], base_dir, chain, scope, where)
        if FORCED_KEY in node:
            scope = self._define_forced(node[FORCED_KEY], scope, where)
        forced = self._forced_params(node, scope) if element else {}
        result = node
        if PARAMS_KEY in node or MACRO_KEY in node or forced:
            own = {key: value for key, value in node.items() if key not in (PARAMS_KEY, MACRO_KEY)}
            merged = self._params(node[PARAMS_KEY], base_dir, chain, scope, where) if PARAMS_KEY in node else {}
            merged = _merge_params(merged, forced)
            if MACRO_KEY in node:
                merged = _merge_params(merged, self._use_macros(node[MACRO_KEY], scope, where))
            merged = _merge_params(merged, own)
            result = {**{key: merged[key] for key in own}, **merged}      # own keys first
        self._check_sections_place(node, result, template, where)
        return result, scope

    @staticmethod
    def _check_sections_place(node: dict, result: dict, template: bool, where: str) -> None:
        """``macros`` / ``force_macros`` belong to a container or a template (``result``: the merged node)."""
        for key in (MACROS_KEY, FORCED_KEY):
            if key in node and not (template or is_include(result) or result.get('type') in CONTAINER_TYPES):
                raise ValueError(f"{where}: `{key}` are defined in a group, a room or a group template "
                                 "(there are no global macros)")

    def _resolve(self, name: str, base_dir: Path, chain: tuple[Path, ...], where: str) -> Path:
        """Path of the included file ``name``; checks it exists and is not circular."""
        path = Path(name.strip()).expanduser()
        path = (path if path.is_absolute() else base_dir / path).resolve()
        if path in chain:
            cycle = ' -> '.join(str(p) for p in (*chain[chain.index(path):], path))
            raise ValueError(f"{where}: circular include: {cycle}")
        if not path.is_file():
            raise FileNotFoundError(f"{where}: file not found: {path}")
        if path not in self.included_files:
            self.included_files.append(path)
        return path

    def _include(self, entry: dict, base_dir: Path, chain: tuple[Path, ...], scope: _Scope) -> list:
        """The expanded elements of the file named by the include ``entry``."""
        name = entry['type'].strip()
        where = f"include {name!r} in {chain[-1]}"
        extra = sorted(key for key in entry if key != 'type')
        if extra:
            raise ValueError(
                f"{where}: an include takes no other keys, got {extra}. To give the included "
                "elements vars, an anchor_point or a repetition, put the include in a group")

        path = self._resolve(name, base_dir, chain, where)
        content = self._read(path)
        content = self._expand(content, path.parent, (*chain, path), scope, elements=isinstance(content, list))
        if content is None:
            return []
        if isinstance(content, list):
            return content
        if isinstance(content, dict):
            unknown = sorted(set(content) - {'elements', 'group_templates'})
            elements = content.get('elements') or []
            if unknown or not isinstance(elements, list):
                raise ValueError(
                    f"{where}: an included file holds a list of elements or a mapping with "
                    f"'elements' (a list) and 'group_templates'; got keys {sorted(content)}")
            self.group_templates.update(content.get('group_templates') or {})
            return elements
        raise ValueError(f"{where}: an included file holds a list of elements, "
                         f"got {type(content).__name__}")

    def _vars(self, value, base_dir: Path, chain: tuple[Path, ...]) -> dict:
        """
        Merge a ``vars`` list (or a single file name) into one mapping, in order.

        Items are variable files (names ending ``.yml`` / ``.yaml``) and
        mappings; a later item wins and an overridden name keeps its position.
        """
        where = f"vars in {chain[-1]}"
        merged: dict = {}
        for item in [value] if isinstance(value, str) else value:
            if _is_yaml_name(item):
                path = self._resolve(item, base_dir, chain, f"{where}: {item.strip()!r}")
                content = self._read(path)
                if content is None:
                    continue
                if isinstance(content, dict) and len(content) == 1 and set(content) <= set(VARS_KEYS):
                    content = next(iter(content.values())) or {}   # written as a `vars:` section
                file_vars = (self._vars(content, path.parent, (*chain, path))
                             if isinstance(content, list) else content)
                if not isinstance(file_vars, dict):
                    raise ValueError(f"{where}: variable file {path} holds a mapping of variables "
                                     f"(or a list of files and mappings), got {type(file_vars).__name__}")
                redefined = [name for name in file_vars if name in merged]
                if redefined:
                    print(f"WARNING: {where}: variable file {path} redefines {redefined}")
                merged.update(file_vars)
            elif isinstance(item, dict):
                merged.update(self._expand(item, base_dir, chain, _Scope()))
            elif item is not None:
                raise ValueError(f"{where}: a vars list holds variable files (.yml / .yaml) and "
                                 f"mappings of variables, got {item!r}")
        return merged

    def _params(self, names, base_dir: Path, chain: tuple[Path, ...], scope: _Scope, where: str) -> dict:
        """The parameters of the files ``names`` (``include``), merged in order (a later file wins)."""
        where = f"include {names!r} for {where}"
        names = _as_list(names)
        if not all(_is_yaml_name(name) for name in names):
            raise ValueError(f"{where}: `include` takes a parameter file (.yml / .yaml) "
                             f"or a list of them")
        merged: dict = {}
        for name in names:
            path = self._resolve(name, base_dir, chain, where)
            content = self._read(path)
            if content is None:
                continue
            if not isinstance(content, dict):
                raise ValueError(f"{where}: a parameter file holds a mapping of parameters, "
                                 f"got {type(content).__name__}")
            # Expanded where it lives: its own includes are relative to its folder
            merged = _merge_params(merged, self._expand(content, path.parent, (*chain, path), scope))
        return merged

    # ------------------------------------------------------------------
    # Macros

    def _use_macros(self, names, scope: _Scope, where: str) -> dict:
        """The parameters of the macros ``names`` (``macro``), merged in order (a later macro wins)."""
        merged: dict = {}
        for name in _as_list(names):
            merged = _merge_params(merged, copy.deepcopy(self._macro(name, scope, where)))
        return merged

    @staticmethod
    def _macro(name, scope: _Scope, where: str) -> dict:
        """The body of the visible macro ``name``."""
        if not isinstance(name, str) or name not in scope.macros:
            hint = " (a file is included with `include:`)" if _is_yaml_name(name) else ""
            raise ValueError(f"{where}: unknown macro {name!r}{hint}; macros visible here: "
                             f"{sorted(scope.macros) or 'none'}")
        return scope.macros[name]

    def _define_macros(self, value, base_dir: Path, chain: tuple[Path, ...], outer: _Scope, where: str) -> _Scope:
        """The scope inside a container: ``outer`` plus the container's ``macros`` section."""
        macros = dict(outer.macros)
        for name, (body, body_dir, body_chain) in self._macro_definitions(value, base_dir, chain, where).items():
            if body is None:
                body = {}
            if not isinstance(body, dict):
                raise ValueError(f"{where}: macro {name!r} holds a mapping of parameters, "
                                 f"got {type(body).__name__}")
            # Expanded where defined: uses the macros visible there (outer ones and earlier ones)
            macros[name] = self._expand(body, body_dir, body_chain, outer.with_macros(dict(macros)))
        return outer.with_macros(macros)

    def _define_forced(self, value, scope: _Scope, where: str) -> _Scope:
        """
        The scope inside a container with its ``force_macros`` added to the outer ones.

        ``value`` is a mapping ``macro name: element types`` (a type, a list of
        types, or nothing / an empty list for every element), a list of names
        or one name.
        """
        where = f"force_macros of {where}"
        if isinstance(value, str):
            value = {value: None}
        elif isinstance(value, list):
            value = {name: None for name in value}
        if not isinstance(value, dict):
            raise ValueError(f"{where}: expected a mapping `macro: element types` or a list of macro names, "
                             f"got {value!r}")
        forced = list(scope.forced)
        for name, types in value.items():
            body = self._macro(name, scope, where)
            types = tuple(_as_list(types)) or None        # nothing / [] = every element
            if types is not None:
                bad = [t for t in types if not isinstance(t, str) or not t]
                if bad:
                    raise ValueError(f"{where}: {name!r} takes an element type or a list of element types "
                                     f"(nothing = every element), got {types!r}")
                containers = [t for t in types if t in CONTAINER_TYPES]
                if containers:
                    raise ValueError(f"{where}: {name!r} lists {containers}; forced macros apply to elements, "
                                     "never to groups and rooms themselves (use `macro` on them)")
            forced.append((name, body, types))
        return _Scope(scope.macros, tuple(forced))

    @staticmethod
    def _forced_params(node: dict, scope: _Scope) -> dict:
        """The forced macros that apply to the element ``node``, merged in order (a later one wins)."""
        element_type = node.get('type')
        if not scope.forced or not isinstance(element_type, str) or element_type in CONTAINER_TYPES \
                or is_include(node):
            return {}
        merged: dict = {}
        for _, body, types in scope.forced:
            if types is None or element_type in types:
                merged = _merge_params(merged, copy.deepcopy(body))
        return merged

    def _macro_definitions(self, value, base_dir: Path, chain: tuple[Path, ...], where: str) -> dict:
        """
        Merge a ``macros`` section (a mapping, a macro file, or a list of both) in order.

        Returns name -> (body, folder, include chain) of the file defining it;
        a later definition wins and keeps the position of the earlier one.
        """
        merged: dict = {}
        for item in [value] if isinstance(value, (str, dict)) else _as_list(value):
            if _is_yaml_name(item):
                path = self._resolve(item, base_dir, chain, f"macros of {where}: {item.strip()!r}")
                content = self._read(path)
                if content is None:
                    continue
                if isinstance(content, dict) and list(content) == [MACROS_KEY]:
                    content = content[MACROS_KEY] or {}      # written as a `macros:` section
                if isinstance(content, list):
                    file_macros = self._macro_definitions(content, path.parent, (*chain, path), where)
                elif isinstance(content, dict):
                    file_macros = {name: (body, path.parent, (*chain, path)) for name, body in content.items()}
                else:
                    raise ValueError(f"macros of {where}: macro file {path} holds a mapping of macros "
                                     f"(or a list of files and mappings), got {type(content).__name__}")
                redefined = [name for name in file_macros if name in merged]
                if redefined:
                    print(f"WARNING: macros of {where}: macro file {path} redefines {redefined}")
                merged.update(file_macros)
            elif isinstance(item, dict):
                merged.update({name: (body, base_dir, chain) for name, body in item.items()})
            elif item is not None:
                raise ValueError(f"macros of {where}: a macros list holds macro files (.yml / .yaml) "
                                 f"and mappings of macros, got {item!r}")
        return merged
