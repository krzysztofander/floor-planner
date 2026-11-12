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

Author: Krzysztof Bartczak
"""

import copy
from pathlib import Path

import yaml

INCLUDE_SUFFIXES = ('.yml', '.yaml')
VARS_KEYS = ('vars', 'constants')
PARAMS_KEY = 'include'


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
        return self._expand(self._read(path), path.parent, (path,))

    # ------------------------------------------------------------------

    def _read(self, path: Path):
        if path not in self._parsed:
            with open(path, encoding='utf-8') as yaml_file:
                self._parsed[path] = yaml.load(yaml_file, Loader=yaml.FullLoader)
        return copy.deepcopy(self._parsed[path])

    def _expand(self, node, base_dir: Path, chain: tuple[Path, ...]):
        """Return ``node`` with the includes in its lists replaced by the included elements."""
        if isinstance(node, dict):
            node = self._params(node, base_dir, chain)
            return {key: (self._vars(value, base_dir, chain)
                          if key in VARS_KEYS and isinstance(value, (str, list))
                          else self._expand(value, base_dir, chain))
                    for key, value in node.items()}
        if isinstance(node, list):
            expanded = []
            for entry in node:
                if isinstance(entry, dict):
                    entry = self._params(entry, base_dir, chain)
                if is_include(entry):
                    expanded.extend(self._include(entry, base_dir, chain))
                else:
                    expanded.append(self._expand(entry, base_dir, chain))
            return expanded
        return node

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

    def _include(self, entry: dict, base_dir: Path, chain: tuple[Path, ...]) -> list:
        """The expanded elements of the file named by the include ``entry``."""
        name = entry['type'].strip()
        where = f"include {name!r} in {chain[-1]}"
        extra = sorted(key for key in entry if key != 'type')
        if extra:
            raise ValueError(
                f"{where}: an include takes no other keys, got {extra}. To give the included "
                "elements vars, an anchor_point or a repetition, put the include in a group")

        path = self._resolve(name, base_dir, chain, where)
        content = self._expand(self._read(path), path.parent, (*chain, path))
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
                merged.update(self._expand(item, base_dir, chain))
            elif item is not None:
                raise ValueError(f"{where}: a vars list holds variable files (.yml / .yaml) and "
                                 f"mappings of variables, got {item!r}")
        return merged

    def _params(self, node: dict, base_dir: Path, chain: tuple[Path, ...]) -> dict:
        """``node`` with the parameter files named by its ``include`` key merged in, as defaults."""
        if PARAMS_KEY not in node:
            return node
        names = node[PARAMS_KEY]
        where = f"include {names!r} in {chain[-1]}"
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
            merged = _merge_params(merged, self._expand(content, path.parent, (*chain, path)))
        own = {key: value for key, value in node.items() if key != PARAMS_KEY}
        merged = _merge_params(merged, own)
        return {**{key: merged[key] for key in own}, **merged}      # the mapping's own keys first
