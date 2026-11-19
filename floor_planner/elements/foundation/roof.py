"""
Roof elements: gable, hipped, single-slope, octant pieces, internal-corner
octant pieces (valley octants), and half gable end walls.

These are separate from landscaping/structures.py so that the garden-structure
module stays focused on ground-level objects while the more specialised roof
geometry lives here, alongside the other architectural foundation elements.

Author: Krzysztof Bartczak
"""

import math
from dataclasses import dataclass

import matplotlib.axes
import numpy as np
from matplotlib.patches import Rectangle, Polygon

from ...utils import rotate_point, render_label_and_id
from ...options import get_element_option, get_label_color
from ..element import Element, RectangularElement
from ...face_textures import FaceSchema, FaceTexturesMixin
from ..vertical_levels import VertInfoRoof
from ...geometry_3d import (GableRoofGeometry3D, HippedRoofGeometry3D,
                             SingleSlopeRoofGeometry3D, HippedRoofOctantGeometry3D,
                             HippedInternalOctantGeometry3D, HalfGableEndGeometry3D)


# ──────────────────────────────────────────────────────────────────────────────
# Faces of the per-face ``textures`` structure
# ──────────────────────────────────────────────────────────────────────────────

def _roof_schema(*slopes: str) -> FaceSchema:
    """Roof faces: the given slopes (group ``slopes``), ``underside`` and ``edges``; no extras."""
    return FaceSchema((*slopes, 'underside', 'edges'), (('slopes', slopes),))


# Roofs with one slope: single-slope roof and the octants
ONE_SLOPE_ROOF_SCHEMA = _roof_schema('slope')
GABLE_ROOF_SCHEMA = _roof_schema('slope_side_a', 'slope_side_b')
HIPPED_ROOF_SCHEMA = _roof_schema('slope_front', 'slope_back', 'slope_left', 'slope_right')


# ──────────────────────────────────────────────────────────────────────────────
# Shared base
# ──────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class RoofAreas:
    """
    Areas of a roof element's outer surface (see docs/features/roof-areas.md).

    ``slope`` is the true surface area, ``footprint`` its projection on the
    plan (eave extensions included), both in m²; per slope face
    ``footprint = slope × cos(angle)``.  ``angles`` are the distinct pitches
    of the faces in degrees, rounded to 0.1 and ascending (one for every roof
    type today); ``faces`` maps a slope face name to ``(slope, footprint, angle)``.
    """

    slope: float
    footprint: float
    angles: tuple[float, ...]
    faces: dict[str, tuple[float, float, float]]

    def angles_text(self) -> str:
        """``45.0°``, or ``35.0°/41.2°`` for a roof with faces of different pitch."""
        return '/'.join(f'{angle:.1f}°' for angle in self.angles)

    def footprint_by_angle(self) -> dict[float, float]:
        """Footprint area per pitch (degrees, rounded to 0.1), ascending."""
        totals: dict[float, float] = {angle: 0.0 for angle in self.angles}
        for _, footprint, angle in self.faces.values():
            totals[angle] += footprint
        return totals


class _RoofBase(FaceTexturesMixin, Element):
    """
    Shared base for roof elements.

    In 2D draws a thin, unfilled dashed rectangle showing the roof footprint.
    In 3D generates a proper roof shape via the geometry mixin.

    YAML parameters (common to GableRoof and HippedRoof):
        anchor_point      – bottom-left corner of the roof footprint
        size              – (x_size, z_size) tuple in metres:
                            x_size = horizontal (left/right in plan view),
                            z_size = vertical   (up/down in plan view)
        height            – ridge height above v_anchor  (default from VertInfoRoof)
        v_anchor          – 3D Y of roof base, i.e. top of supporting walls
                            (default 2.70 m from VertInfoRoof)
        orientation_angle – rotation in degrees  (default 0)
        color             – outline colour in 2D  (default '#8B4513')
        label             – optional label string
        draw_edge_a       – draw the footprint edge perpendicular to the ridge
                            at local 0 (default True)
        draw_edge_b       – draw the footprint edge perpendicular to the ridge
                            at the far end (default True)
        draw_x_axis_edge  – draw the footprint edge parallel to the local X axis
                            at z = z_axis_size (default True).  Only honoured when
                            the ridge runs along X; this is the high-eave edge
                            (ridge) of a single-slope roof.
        inner_height      – 3D: rise of the underside (ceiling) plane above
                            v_anchor; default None = ``height`` (underside parallel
                            to the outer surface).  Any value: lower for a scissor
                            truss, 0 for a flat ceiling.  With an eave
                            extension the underside bends at the footprint's eave
                            line: the overhang's bottom is parallel to the roof.
        textures          – optional per-face textures for the 3D export (see
                            ``floor_planner.face_textures``); faces: the slopes of
                            the roof type (``_face_schema``), ``underside``, ``edges``

    The two footprint edges parallel to the ridge at the other positions are
    always drawn.
    """

    default_layer = 'roof'

    # 3D export: textures stay upright on every face, image bottom at the lowest point
    _downhill_uvs = True

    # Per-face textures: faces of the roof type; 3 m texture tiles unless set otherwise
    _face_schema = ONE_SLOPE_ROOF_SCHEMA
    _default_textures = {'default': {'scale_meters': 3.0}}

    # 2D line styles shared by all roof elements
    EDGE_LINEWIDTH = 1.5           # footprint / ridge / hip edges
    EDGE_LINESTYLE = '--'
    VALLEY_EDGE_LINESTYLE = '-.'   # internal (valley) octant edges
    EXTENSION_LINEWIDTH = 1.5      # overhang (extension) indicator lines
    EXTENSION_LINESTYLE = ':'
    # Area text on the drawing (option ``area``): the style of a room's ``inner_area``
    AREA_FONT_SIZE = 11
    AREA_COLOR = 'gray'

    def __init__(
            self,
            anchor_point: tuple[float, float],
            size: tuple[float, float],
            height: float | None = None,
            v_anchor: float | None = None,
            orientation_angle: float | None = None,
            color: str = '#8B4513',
            label: str | None = None,
            id: str | None = None,
            draw_edge_a: bool = True,
            draw_edge_b: bool = True,
            draw_x_axis_edge: bool = True,
            textures: dict | None = None,
            inner_height: float | None = None,
            purpose: str | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            color=color,
            label=label,
            id=id,
            v_anchor=v_anchor,
            height=height if height is not None else self._default_height(),
        )
        self._init_face_textures(textures)
        # 3D: rise of the underside above v_anchor; None = height (parallel to the outer surface)
        self.inner_height = inner_height
        self.x_axis_size = size[0]
        self.z_axis_size = size[1]
        self.orientation_angle = orientation_angle
        self.draw_edge_a = draw_edge_a
        self.draw_edge_b = draw_edge_b
        self.draw_x_axis_edge = draw_x_axis_edge
        # Groups the roof in the floor plan report (``roof_areas``), like a room's purpose
        self.purpose = purpose
        self._roof_areas: RoofAreas | None = None

    def roof_areas(self) -> RoofAreas:
        """
        Slope area, footprint and pitch of the roof, from its outer surface.

        The surface at ``height`` (as the 3D export builds it, extensions
        included) is summed triangle by triangle per slope face: the 3D area
        gives the slope area, the area of the plan projection the footprint,
        and ``acos(footprint / slope)`` the pitch.  ``roof_thickness`` and
        ``inner_height`` do not change the outer surface and are ignored.
        """
        if self._roof_areas is None:
            vertices, triangles, face_groups, _ = self._roof_surface(self.height, False)
            points = np.asarray(vertices, dtype=float)
            faces: dict[str, tuple[float, float, float]] = {}
            for name, indices in face_groups.items():
                corners = np.asarray([triangles[i] for i in indices], dtype=int)
                a, b, c = (points[corners[:, k]] for k in range(3))
                normals = np.cross(b - a, c - a)
                slope = float(np.linalg.norm(normals, axis=1).sum() / 2)
                footprint = float(np.abs(normals[:, 1]).sum() / 2)
                angle = math.degrees(math.acos(min(1.0, footprint / slope))) if slope > 0 else 0.0
                faces[name] = (slope, footprint, round(angle, 1))
            angles = tuple(sorted({angle for _, _, angle in faces.values()}))
            self._roof_areas = RoofAreas(slope=sum(f[0] for f in faces.values()),
                                         footprint=sum(f[1] for f in faces.values()),
                                         angles=angles, faces=faces)
        return self._roof_areas

    def _draw_area(self, ax: matplotlib.axes.Axes, center: tuple[float, float], rotation: float,
                   below_label: bool) -> None:
        """
        The area text (``options.<Roof>.area``): footprint / slope area to 0.1 m²
        and the pitch to 0.1°, in the style of a room's ``inner_area``, one line
        below the label when a label is drawn.
        """
        areas = self.roof_areas()
        text = f"{areas.footprint:.1f}m²/{areas.slope:.1f}m²\n{areas.angles_text()}"
        # One label line (9 pt) plus the box padding, in the roof's own frame
        offset = 13.0 if below_label else 0.0
        angle = math.radians(rotation)
        ax.annotate(
            text, xy=center, xytext=(offset * math.sin(angle), -offset * math.cos(angle)),
            textcoords='offset points', rotation=rotation, rotation_mode='anchor',
            verticalalignment='top' if below_label else 'center', horizontalalignment='center',
            color=self.AREA_COLOR, fontsize=self.AREA_FONT_SIZE,
            bbox={'boxstyle': 'round', 'facecolor': 'white', 'alpha': 0.75, 'edgecolor': 'none'},
        )

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """
        Draw roof footprint as dashed lines.

        The two edges parallel to the ridge are always drawn; the edges
        perpendicular to the ridge are drawn conditionally: ``draw_edge_a`` for
        the one at local 0, ``draw_edge_b`` for the one at the far end.
        """
        draw_color = self.get_draw_color()
        if draw_color is None:
            return

        x = self.x_axis_size
        z = self.z_axis_size
        angle_rad = math.radians(self.orientation_angle if self.orientation_angle else 0)

        def w(lx, lz):
            return rotate_point(self.anchor_point, lx, lz, angle_rad)

        # Same ridge-direction rule as GableRoof.draw
        if (self.orientation_angle is not None) or x >= z:
            # Ridge along X: parallel edges at lz=0 / lz=z, perpendicular at lx=0 / lx=x
            edges = [
                ((0, 0), (x, 0), True),
                ((0, z), (x, z), self.draw_x_axis_edge),
                ((0, 0), (0, z), self.draw_edge_a),
                ((x, 0), (x, z), self.draw_edge_b),
            ]
        else:
            # Ridge along Z: parallel edges at lx=0 / lx=x, perpendicular at lz=0 / lz=z
            edges = [
                ((0, 0), (0, z), True),
                ((x, 0), (x, z), True),
                ((0, 0), (x, 0), self.draw_edge_a),
                ((0, z), (x, z), self.draw_edge_b),
            ]

        for start, end, enabled in edges:
            if not enabled:
                continue
            p0 = w(*start)
            p1 = w(*end)
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                    color=draw_color, linewidth=self.EDGE_LINEWIDTH, linestyle=self.EDGE_LINESTYLE,
                    zorder=self.get_zorder())

        rotation = self.orientation_angle if self.orientation_angle else 0
        center = rotate_point(self.anchor_point, self.x_axis_size / 2, self.z_axis_size / 2,
                              math.radians(rotation))
        self._draw_label_and_area(ax, center, rotation)

    def _draw_label_and_area(self, ax: matplotlib.axes.Axes, center: tuple[float, float], rotation: float) -> None:
        """The label (and ID) at ``center``, and under it the area text when the ``area`` option is on."""
        if self.label:
            render_label_and_id(
                ax=ax,
                element=self,
                element_type=self.__class__.__name__,
                position=center,
                rotation=rotation
            )
        if get_element_option(self.__class__.__name__, 'area', False):
            label_drawn = self.label is not None and get_label_color(self.__class__.__name__) is not None
            self._draw_area(ax, center, rotation, below_label=label_drawn)


# ──────────────────────────────────────────────────────────────────────────────
# Rectangular roof types
# ──────────────────────────────────────────────────────────────────────────────

class GableRoof(VertInfoRoof, GableRoofGeometry3D, _RoofBase):
    """
    Gable roof element.

    Two sloping planes meeting at a ridge; triangular gable walls at each end.
    The ridge runs along the *longer* plan dimension (or along X when square).

    In 2D: unfilled dashed rectangle showing the footprint.
    In 3D: proper gable roof geometry with no bottom face.

    YAML type: ``gable_roof``

    Extra YAML parameters beyond _RoofBase:
        extension_a  – extend the "a" slope plane outward in plan (metres, default 0)
        extension_b  – extend the "b" slope plane outward in plan (metres, default 0)

        When the ridge runs along X (x_axis_size >= z_axis_size):
          extension_a extends the front slope (plan-z = 0 side)
          extension_b extends the back  slope (plan-z = z side)
        When the ridge runs along Z:
          extension_a extends the left  slope (plan-x = 0 side)
          extension_b extends the right slope (plan-x = x side)

        The extension value is the 2D horizontal distance; the slope plane simply
        grows outward — its ridge line stays in place.
        draw_ridge   – draw the ridge line in 2D (default True)

    Faces for ``textures``: ``slope_side_a`` (the slope ``extension_a`` extends),
    ``slope_side_b`` (the slope ``extension_b`` extends), ``underside``, ``edges``.
    """

    _face_schema = GABLE_ROOF_SCHEMA

    def __init__(
            self,
            anchor_point: tuple[float, float],
            size: tuple[float, float],
            height: float | None = None,
            v_anchor: float | None = None,
            orientation_angle: float | None = None,
            color: str = '#8B4513',
            label: str | None = None,
            id: str | None = None,
            extension_a: float = 0,
            extension_b: float = 0,
            roof_thickness: float = 0.4,
            inner_height: float | None = None,
            draw_edge_a: bool = True,
            draw_edge_b: bool = True,
            draw_ridge: bool = True,
            textures: dict | None = None,
            purpose: str | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            size=size,
            height=height,
            v_anchor=v_anchor,
            orientation_angle=orientation_angle,
            color=color,
            label=label,
            id=id,
            textures=textures,
            inner_height=inner_height,
            purpose=purpose,
            draw_edge_a=draw_edge_a,
            draw_edge_b=draw_edge_b,
            draw_x_axis_edge=True,  # outline edge at lz=z must always be drawn; the ridge is drawn separately below
        )
        self.draw_ridge = draw_ridge
        self.extension_a = extension_a or 0
        self.extension_b = extension_b or 0
        self.roof_thickness = roof_thickness or 0.4

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw roof footprint + extension indicators."""
        super().draw(ax)

        draw_color = self.get_draw_color()
        if draw_color is None:
            return

        x = self.x_axis_size
        z = self.z_axis_size
        angle_rad = math.radians(self.orientation_angle if self.orientation_angle  else 0)

        def w(lx, lz):
            return rotate_point(self.anchor_point, lx, lz, angle_rad)

        # Ridge line, same style as the base footprint edges
        if self.draw_ridge:
            if (self.orientation_angle is not None) or x >= z:
                r0, r1 = w(0, z / 2), w(x, z / 2)
            else:
                r0, r1 = w(x / 2, 0), w(x / 2, z)
            ax.plot([r0[0], r1[0]], [r0[1], r1[1]],
                    color=draw_color, linewidth=self.EDGE_LINEWIDTH, linestyle=self.EDGE_LINESTYLE, zorder=self.get_zorder())

        if (self.orientation_angle is not None) or x >= z:
            # Ridge along X; extensions in the z direction
            # If orientation_angle is specified always assume to draw as if the ridge was along X, no automation
            if self.extension_a > 0:
                p0 = w(0, -self.extension_a)
                p1 = w(x, -self.extension_a)
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                        color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE, zorder=self.get_zorder())
            if self.extension_b > 0:
                p0 = w(0, z + self.extension_b)
                p1 = w(x, z + self.extension_b)
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                        color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE, zorder=self.get_zorder())
        else:
            # Ridge along Z; extensions in the x direction
            if self.extension_a > 0:
                p0 = w(-self.extension_a, 0)
                p1 = w(-self.extension_a, z)
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                        color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE, zorder=self.get_zorder())
            if self.extension_b > 0:
                p0 = w(x + self.extension_b, 0)
                p1 = w(x + self.extension_b, z)
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                        color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE, zorder=self.get_zorder())


class HippedRoof(VertInfoRoof, HippedRoofGeometry3D, _RoofBase):
    """
    Hipped roof element.

    All four sides slope toward the centre.
    Square plan → pyramid.  Rectangular plan → elongated hipped roof with
    a short ridge and triangular hip faces at the short ends.

    In 2D: unfilled dashed rectangle showing the footprint.
    In 3D: proper hipped/pyramid geometry with no bottom face.

    YAML type: ``hipped_roof``

    Parameters: see _RoofBase.
    Extra parameters: roof_thickness (default 0.4), inner_height (see _RoofBase)

    Faces for ``textures``: ``slope_front`` / ``slope_back`` / ``slope_left`` /
    ``slope_right`` (the slope facing local −Z / +Z / −X / +X, hips included),
    ``underside``, ``edges``.
    """

    _face_schema = HIPPED_ROOF_SCHEMA

    def __init__(
            self,
            anchor_point: tuple[float, float],
            size: tuple[float, float],
            height: float | None = None,
            v_anchor: float | None = None,
            orientation_angle: float = 0,
            color: str = '#8B4513',
            label: str | None = None,
            id: str | None = None,
            roof_thickness: float = 0.4,
            inner_height: float | None = None,
            textures: dict | None = None,
            purpose: str | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            size=size,
            height=height,
            v_anchor=v_anchor,
            orientation_angle=orientation_angle,
            color=color,
            label=label,
            id=id,
            textures=textures,
            inner_height=inner_height,
            purpose=purpose,
        )
        self.roof_thickness = roof_thickness or 0.4


class SingleSlopeRoof(VertInfoRoof, SingleSlopeRoofGeometry3D, _RoofBase):
    """
    Single-slope (mono-pitch / lean-to) roof element.

    One rectangular sloping plane:
      - the low eave runs along plan-z = 0 at v_anchor
      - the high eave runs along plan-z = z_axis_size at v_anchor + height

    In 2D: unfilled dashed rectangle showing the footprint plus a dotted line
           on the low eave if ``extension`` > 0.
    In 3D: single sloping quad, no gable end caps.

    YAML type: ``single_slope_roof``

    Extra YAML parameters beyond _RoofBase:
        extension   – extend the low-eave edge outward in the plan-z direction
                      (horizontal distance in metres, default 0)
        draw_ridge  – draw the high-eave edge (ridge) in 2D (default True)
    """

    def __init__(
            self,
            anchor_point: tuple[float, float],
            size: tuple[float, float],
            height: float | None = None,
            v_anchor: float | None = None,
            orientation_angle: float = 0,
            color: str = '#8B4513',
            label: str | None = None,
            id: str | None = None,
            extension: float = 0,
            roof_thickness: float = 0.4,
            inner_height: float | None = None,
            draw_edge_a: bool = True,
            draw_edge_b: bool = True,
            draw_ridge: bool = True,
            textures: dict | None = None,
            purpose: str | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            size=size,
            height=height,
            v_anchor=v_anchor,
            orientation_angle=orientation_angle,
            color=color,
            label=label,
            id=id,
            textures=textures,
            inner_height=inner_height,
            purpose=purpose,
            draw_edge_a=draw_edge_a,
            draw_edge_b=draw_edge_b,
            draw_x_axis_edge=draw_ridge,
        )
        self.extension = extension or 0
        self.roof_thickness = roof_thickness or 0.4

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw footprint dashed rectangle + optional extension dotted line."""
        super().draw(ax)

        if self.extension <= 0:
            return
        draw_color = self.get_draw_color()
        if draw_color is None:
            return

        angle_rad = math.radians(self.orientation_angle)

        def w(lx, lz):
            return rotate_point(self.anchor_point, lx, lz, angle_rad)

        p0 = w(0,               -self.extension)
        p1 = w(self.x_axis_size, -self.extension)
        ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE, zorder=self.get_zorder())


# ──────────────────────────────────────────────────────────────────────────────
# External corner octant elements (apex / pyramid pieces)
# ──────────────────────────────────────────────────────────────────────────────

# Label / area text of an octant: at this fraction of the depth from the anchor
# (apex of an external, valley of an internal octant) towards the eave / ridge
# edge, centred in the triangle's width there.  Further from the anchor than the
# centroid (2/3), so that the texts of octants meeting at one point stay apart:
# an external octant's text sits 1/4 of the way up from the eave, an internal
# octant's 3/4 of the way up from the valley.
OCTANT_LABEL_DEPTH = 0.75


def _octant_label_point(w, x: float, z: float, left: bool) -> tuple[float, float]:
    """Plan position of an octant's label, ``w`` mapping local (lx, lz) to the plan."""
    lz = OCTANT_LABEL_DEPTH * z
    lx = OCTANT_LABEL_DEPTH * x / 2            # half the triangle's width at that depth
    return w(-lx if left else lx, lz)


class _HippedRoofOctantBase(VertInfoRoof, HippedRoofOctantGeometry3D, _RoofBase):
    """
    Base for 1/8th pyramid octant pieces.

    A true octant covers a 45° sector of a square pyramid, formed by cutting
    along all 4 axes of symmetry.  Its eave edge runs from an edge-midpoint
    to the adjacent base corner — a right-angle triangle in plan.

    ``anchor_point`` is the **apex** (ridge tip) — rotation pivot in both plan
    and 3D.  ``size = (x_axis_size, z_axis_size)``:
      - x_axis_size: lateral offset from midpoint to corner (= half the pyramid
                     base width for a square pyramid)
      - z_axis_size: depth from apex to eave (= half the pyramid base depth)

    For a square pyramid of base 2d×2d use size=[d, d].
    Combine 4 right + 4 left at 0°/90°/180°/270° to form a complete pyramid.

    YAML types: ``hipped_roof_octant_left``, ``hipped_roof_octant_right``

    Extra YAML parameter:
        extension  – extend the eave outward from the apex, preserving slope
                     angle (horizontal metres, default 0)
        draw_long_edge  – draw the hypotenuse (apex → corner) in 2D (default True)
        draw_short_edge – draw the leg along the pointing direction
                          (apex → midpoint) in 2D (default False).
                          The eave edge (midpoint → corner) is always drawn.
    """

    def __init__(
            self,
            anchor_point: tuple[float, float],
            size: tuple[float, float],
            height: float | None = None,
            v_anchor: float | None = None,
            orientation_angle: float = 0,
            color: str = '#8B4513',
            label: str | None = None,
            id: str | None = None,
            extension: float = 0,
            roof_thickness: float = 0.4,
            inner_height: float | None = None,
            draw_long_edge: bool = True,
            draw_short_edge: bool = False,
            textures: dict | None = None,
            purpose: str | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            size=size,
            height=height,
            v_anchor=v_anchor,
            orientation_angle=orientation_angle,
            color=color,
            label=label,
            id=id,
            textures=textures,
            inner_height=inner_height,
            purpose=purpose,
        )
        self.extension = extension or 0
        self.roof_thickness = roof_thickness or 0.4
        self.draw_long_edge = draw_long_edge
        self.draw_short_edge = draw_short_edge

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw the right-triangle footprint with its apex at anchor_point."""
        draw_color = self.get_draw_color()
        if draw_color is None:
            return

        x = self.x_axis_size
        z = self.z_axis_size
        angle_rad = math.radians(self.orientation_angle)

        def w(lx, lz):
            return rotate_point(self.anchor_point, lx, lz, angle_rad)

        tip    = self.anchor_point
        mid    = w(0,                                   z)   # edge midpoint
        corner = w(-x if self._octant_left else x,      z)   # base corner

        edges = [
            (mid, corner, True),                    # eave
            (tip, corner, self.draw_long_edge),     # hypotenuse
            (tip, mid, self.draw_short_edge),       # leg along pointing direction
        ]
        for p0, p1, enabled in edges:
            if enabled:
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                        color=draw_color, linewidth=self.EDGE_LINEWIDTH, linestyle=self.EDGE_LINESTYLE,
                        zorder=self.get_zorder())

        if self.extension > 0:
            z_ext = z + self.extension
            x_ext = x + self.extension
            p0 = w(0,                                        z_ext)
            p1 = w(-x_ext if self._octant_left else x_ext,  z_ext)
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                    color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE,
                    zorder=self.get_zorder())

        self._draw_label_and_area(ax, _octant_label_point(w, x, z, self._octant_left), self.orientation_angle)


class HippedRoofOctantLeft(_HippedRoofOctantBase):
    """
    Left octant (1/8th pyramid): the base corner lies to the LEFT of the
    pointing direction when orientation_angle=0.

    Combine with HippedRoofOctantRight at the same anchor_point and
    orientations to assemble a pyramid or complex hipped roof.

    YAML type: ``hipped_roof_octant_left``
    """
    _octant_left = True


class HippedRoofOctantRight(_HippedRoofOctantBase):
    """
    Right octant (1/8th pyramid): the base corner lies to the RIGHT of the
    pointing direction when orientation_angle=0.

    YAML type: ``hipped_roof_octant_right``
    """
    _octant_left = False


# ──────────────────────────────────────────────────────────────────────────────
# Internal corner octant elements (valley / drain-to-centre)
# ──────────────────────────────────────────────────────────────────────────────

class _HippedInternalOctantBase(VertInfoRoof, HippedInternalOctantGeometry3D, _RoofBase):
    """
    Base for 1/8th inverted-pyramid octant pieces.

    Models the **inside** corner of a complex roof — a valley where two roof
    planes meet and water drains inward.  It is the dual of
    ``_HippedRoofOctantBase``:

    * External octant: anchor_point is the **apex** (HIGH ridge tip); the
      triangular slope descends from there to the LOW eave.
    * Internal octant: anchor_point is the **valley** (LOW drain point); the
      triangular slope ascends from there to the HIGH eave/ridge edges.

    ``anchor_point`` is the **valley bottom** — the lowest point and the
    rotation pivot in both plan and 3D.

    The plan-view triangle is identical to the external octant:
      - anchor/valley at (0, 0)      ← LOW  (v_anchor)
      - mid            at (0, z)     ← HIGH (v_anchor + height)
      - corner (right) at (+x, z)    ← HIGH
      - corner (left)  at (-x, z)    ← HIGH

    Combine 4 right + 4 left at 0°/90°/180°/270° (all at the same centre
    valley point) to form a complete inverted pyramid (drain-to-centre patio
    roof).

    YAML types: ``hipped_internal_octant_left``, ``hipped_internal_octant_right``

    YAML parameters:
        anchor_point      – valley bottom (LOW), rotation pivot
        size              – (x_axis_size, z_axis_size) in metres
        height            – vertical rise from valley to eave (default from VertInfoRoof)
        v_anchor          – 3D Y of valley base (default 2.70 m from VertInfoRoof)
        orientation_angle – rotation in degrees  (default 0)
        color             – outline colour in 2D  (default '#8B4513')
        label             – optional label string
        extension         – extend the HIGH eave edge outward (horizontal metres, default 0)
        roof_thickness    – inner surface offset for 3D export (default 0.4)
        inner_height      – 3D rise of the underside from the valley to the eave
                            (default None = height; any value)
        draw_long_edge    – draw the hypotenuse (valley → corner) in 2D (default True)
        draw_short_edge   – draw the leg along the pointing direction
                            (valley → midpoint) in 2D (default False).
        draw_ridge        – draw the ridge line (midpoint → corner) in 2D (default True)
    """

    def __init__(
            self,
            anchor_point: tuple[float, float],
            size: tuple[float, float],
            height: float | None = None,
            v_anchor: float | None = None,
            orientation_angle: float = 0,
            color: str = '#8B4513',
            label: str | None = None,
            id: str | None = None,
            extension: float = 0,
            roof_thickness: float = 0.4,
            inner_height: float | None = None,
            draw_long_edge: bool = True,
            draw_short_edge: bool = False,
            draw_ridge: bool = True,
            textures: dict | None = None,
            purpose: str | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            size=size,
            height=height,
            v_anchor=v_anchor,
            orientation_angle=orientation_angle,
            color=color,
            label=label,
            id=id,
            textures=textures,
            inner_height=inner_height,
            purpose=purpose,
        )
        self.extension = extension or 0
        self.roof_thickness = roof_thickness or 0.4
        self.draw_ridge = draw_ridge
        self.draw_long_edge = draw_long_edge
        self.draw_short_edge = draw_short_edge

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw the right-triangle footprint with its valley at anchor_point."""
        draw_color = self.get_draw_color()
        if draw_color is None:
            return

        x = self.x_axis_size
        z = self.z_axis_size
        angle_rad = math.radians(self.orientation_angle)

        def w(lx, lz):
            return rotate_point(self.anchor_point, lx, lz, angle_rad)

        tip    = self.anchor_point
        mid    = w(0,                                   z)   # eave midpoint
        corner = w(-x if self._octant_left else x,      z)   # eave corner

        edges = [
            (mid, corner, self.draw_ridge),         # ridge line
            (tip, corner, self.draw_long_edge),     # hypotenuse
            (tip, mid, self.draw_short_edge),       # leg along pointing direction
        ]
        for p0, p1, enabled in edges:
            if enabled:
                ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                        color=draw_color, linewidth=self.EDGE_LINEWIDTH, linestyle=self.VALLEY_EDGE_LINESTYLE,
                        zorder=self.get_zorder())

        if self.extension > 0:
            z_ext = z + self.extension
            x_ext = x + self.extension
            p0 = w(0,                                        z_ext)
            p1 = w(-x_ext if self._octant_left else x_ext,  z_ext)
            ax.plot([p0[0], p1[0]], [p0[1], p1[1]],
                    color=draw_color, linewidth=self.EXTENSION_LINEWIDTH, linestyle=self.EXTENSION_LINESTYLE,
                    zorder=self.get_zorder())

        self._draw_label_and_area(ax, _octant_label_point(w, x, z, self._octant_left), self.orientation_angle)


class HippedInternalOctantLeft(_HippedInternalOctantBase):
    """
    Left internal octant (1/8th inverted pyramid): the eave corner lies to the
    LEFT of the pointing direction when orientation_angle=0.

    YAML type: ``hipped_internal_octant_left``
    """
    _octant_left = True


class HippedInternalOctantRight(_HippedInternalOctantBase):
    """
    Right internal octant (1/8th inverted pyramid): the eave corner lies to the
    RIGHT of the pointing direction when orientation_angle=0.

    YAML type: ``hipped_internal_octant_right``
    """
    _octant_left = False


# ──────────────────────────────────────────────────────────────────────────────
# Half gable end wall / glass elements
# ──────────────────────────────────────────────────────────────────────────────

class _HalfGableEndBase(VertInfoRoof, HalfGableEndGeometry3D, RectangularElement):
    """
    Shared base for half gable end walls: one half of the triangle that closes
    the end of a gable roof, as a wall with a sloped top.

    Takes the parameters of an ordinary wall.  The wall is 0 high at
    ``anchor_point`` (where the roof slope starts rising) and ``height`` high
    at the far end of ``length`` (under the ridge).  Two half gable ends on
    opposite slopes, one rotated by 180° against the other, close one end of
    a gable roof.

    In 2D draws a hollow rectangle with dashed edges (the wall footprint).
    In 3D generates a prism with a right-triangle cross-section.

    YAML parameters:
        anchor_point      – start of the slope (bottom-left corner of the
                            footprint when orientation_angle = 0)
        length            – horizontal distance from the anchor to the ridge
        thickness         – wall thickness
        orientation_angle – rotation in degrees around the anchor (default 0)
        height            – rise from v_anchor to the ridge (default 2.5 m, as GableRoof)
        v_anchor          – 3D Y of the base, i.e. top of the walls below
                            (default 2.70 m, as GableRoof)
        color             – 2D outline colour (default 'grey')
        label             – optional label string
        id                – optional explicit ID
        textures          – optional per-face textures (faces front, back,
                            right, bottom, top; see floor_planner.face_textures)
    """

    default_layer = 'roof'

    # 2D outline style
    EDGE_LINEWIDTH = 1.5
    EDGE_LINESTYLE = (0, (5, 5))        # more spread dashes

    def __init__(
            self,
            anchor_point: tuple[float, float],
            length: float,
            thickness: float,
            orientation_angle: float = 0,
            color: str = 'grey',
            label: str | None = None,
            id: str | None = None,
            v_anchor: float | None = None,
            height: float | None = None,
            textures: dict | None = None,
    ):
        super().__init__(
            anchor_point=anchor_point,
            orientation_angle=orientation_angle,
            length=length,
            thickness=thickness,
            color=color,
            label=label,
            id=id,
            v_anchor=v_anchor,
            height=height,
            textures=textures,
        )

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw the footprint as a hollow rectangle with dashed edges."""
        draw_color = self.get_draw_color()
        if draw_color is None:
            return

        patch = Rectangle(
            self.anchor_point,
            self.length,
            self.thickness,
            angle=self.orientation_angle,
            fill=False,
            edgecolor=draw_color,
            linewidth=self.EDGE_LINEWIDTH,
            linestyle=self.EDGE_LINESTYLE,
        )
        patch.set_zorder(self.get_zorder())
        ax.add_patch(patch)

        render_label_and_id(
            ax,
            self,
            type(self).__name__,
            self.anchor_point,
            self.orientation_angle,
            label_prefix="__",
            id_prefix="__",
        )


class HalfGableEnd(_HalfGableEndBase):
    """
    Half gable end wall: opaque wall with a sloped top, closing one half of
    the end of a gable roof.

    YAML type: ``half_gable_end``
    """


class HalfGableEndGlass(_HalfGableEndBase):
    """
    Half gable end glass: transparent variant of ``HalfGableEnd`` for glazed
    gable ends or winter gardens.

    YAML type: ``half_gable_end_glass``
    """
