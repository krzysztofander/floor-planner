"""
3D geometry generation mixins for floor plan elements.

This module provides mixin classes that add 3D geometry generation capabilities
to 2D floor plan elements. Elements can generate vertices, faces, and texture
coordinates for export to glTF.

The geometry generation uses the existing vertical positioning system (v_anchor, height)
to extrude 2D elements into 3D objects.
"""

from abc import ABC, abstractmethod
import math
from typing import TYPE_CHECKING

from .face_textures import CIRCULAR_SCHEMA, FaceTexturesMixin
from .utils import rotate_point

if TYPE_CHECKING:
    from .elements.element import Element


def is_3d_eligible(element: 'Element') -> bool:
    """
    Check if an element is eligible for 3D model generation.
    
    Args:
        element: The element to check
        
    Returns:
        True if element should be exported to 3D, False otherwise
        
    Excludes:
        - Info elements (DimensionArrow, PointingArrow, TextBox) - non-physical annotations
        - Room containers - just coordinate systems, children are generated
        - Elements with height = 0.0
        - Elements with color = 'invisible'
        - Elements with zero dimensions (length, thickness, diameter)
    """
    from .elements.symbols.info import DimensionArrow, PointingArrow, TextBox
    from .floor_plan import Room

    if element.isList():
        return any(is_3d_eligible(sub_element) for sub_element in element.getList())

    if isinstance(element, (DimensionArrow, PointingArrow, TextBox, Room)):
        return False
    
    if element.height == 0.0:
        return False
    
    if hasattr(element, 'color') and element.color == 'invisible':
        return False
    
    # Check for zero dimensions
    if hasattr(element, 'length') and element.length == 0.0:
        return False
    
    if hasattr(element, 'thickness') and element.thickness == 0.0:
        return False
    
    if hasattr(element, 'diameter') and element.diameter == 0.0:
        return False
    
    return True


class Generate3DMixin(ABC):
    """
    Abstract base class for 3D geometry generation.
    
    Subclasses must implement generate_vertices_and_indices() to provide
    3D geometry data for glTF export.
    """
    
    @abstractmethod
    def generate_vertices_and_indices(self) -> tuple[list[tuple[float, float, float]], 
                                                      list[tuple[int, int, int]], 
                                                      dict[str, list[int]]]:
        """
        Generate 3D vertices, triangle indices, and face groups for this element.
        
        Returns:
            tuple containing:
            - vertices: List of (x, y, z) vertex coordinates
            - indices: List of (v1, v2, v3) triangle indices (0-based, relative to this element)
            - face_groups: Dict mapping face names to lists of triangle indices
                          e.g., {'front': [0, 1], 'back': [2, 3], 'top': [4, 5]}
                          Used for multi-texture support
        """
        pass


class RectangularGeometry3D(FaceTexturesMixin, Generate3DMixin):
    """
    3D geometry generation for rectangular elements (walls, doors, windows, furniture).
    
    Generates a box with 8 vertices (4 bottom, 4 top) and 12 triangles (2 per face, 6 faces).
    
    Uses element properties:
        - anchor_point (x, z) - bottom-left corner in 2D floor plan
        - length, thickness - horizontal dimensions
        - orientation_angle - rotation around vertical axis
        - v_anchor - Y coordinate of bottom
        - height - Y extent (top = v_anchor + height)

    Per-face textures and lighting come from the element's ``textures`` structure
    (see ``floor_planner.face_textures``), falling back to the class default
    ``_default_textures`` and then to the element type's ``.mtl`` file.
    """

    # ``textures`` support (_face_schema = box faces, _default_textures, _extra_faces,
    # _init_face_textures(), get_face_textures(), ...) comes from FaceTexturesMixin.

    # True when every face has its own vertices (not the 8-vertex box): the exporter then
    # projects UVs and assigns per-face materials face by face (vessels, half gable ends)
    _planar_faces: bool = False

    def _get_3d_thickness(self) -> float:
        """Depth of the 3D box (local Z); ``thickness`` unless a subclass needs a different one."""
        return self.thickness

    def _get_expansion_halves(self) -> tuple[float, float, float]:
        """
        Expansion for z-fighting prevention applied on each side: (length, thickness, height).

        Preferred interface: _get_3d_expansion() returns (length_exp, thickness_exp, height_exp)
        each value is the total expansion; half is applied on each side.
        Legacy fallback: _get_geometric_offset() returns one value for both length and thickness.
        """
        if hasattr(self, '_get_3d_expansion'):
            length_exp, thickness_exp, height_exp = self._get_3d_expansion()
        elif hasattr(self, '_get_geometric_offset'):
            geo_offset = self._get_geometric_offset()
            length_exp = geo_offset
            thickness_exp = geo_offset
            height_exp = 0.0
        else:
            length_exp = thickness_exp = height_exp = 0.0
        return length_exp / 2, thickness_exp / 2, height_exp / 2

    def generate_vertices_and_indices(self) -> tuple[list[tuple[float, float, float]], 
                                                      list[tuple[int, int, int]], 
                                                      dict[str, list[int]]]:
        """Generate box geometry with 8 vertices and 12 triangles."""
        
        length_half, thickness_half, height_half = self._get_expansion_halves()
        thickness = self._get_3d_thickness()

        # Get bottom corners in 2D (before rotation)
        # Rectangular elements: length along X, thickness along Z
        # Centered expansion: extend equally on both sides
        local_corners = [
            (-length_half, -thickness_half),                                          # bottom-left
            (self.length + length_half, -thickness_half),                             # bottom-right
            (self.length + length_half, thickness + thickness_half),                  # top-right
            (-length_half, thickness + thickness_half)                                # top-left
        ]

        # Rotate corners around anchor point
        rotated_corners = self._rotate_corners(local_corners, self.anchor_point,
                                               self.orientation_angle)

        # Generate 3D vertices
        vertices = []

        # Bottom face (Y = v_anchor - height_half)
        for x, z in rotated_corners:
            vertices.append((x, self.v_anchor - height_half, z))

        # Top face (Y = v_anchor + height + height_half)
        for x, z in rotated_corners:
            vertices.append((x, self.v_anchor + self.height + height_half, z))
        
        # Generate triangle indices for 6 faces (12 triangles total)
        # Indices are 0-based relative to this element's vertices
        # Winding order: counter-clockwise when viewed from OUTSIDE produces outward normals
        indices = []
        face_groups = {}
        
        # Bottom face (indices 0-3) - normal should point down (0, -1, 0)
        # When looking from below (outside), vertices should be counter-clockwise
        bottom_tris = [
            (0, 1, 2),  # triangle 1: left → right → top-right (CCW from below)
            (0, 2, 3)   # triangle 2: left → top-right → top-left (CCW from below)
        ]
        indices.extend(bottom_tris)
        face_groups['bottom'] = [0, 1]
        
        # Top face (indices 4-7) - normal should point up (0, 1, 0)
        # When looking from above (outside), vertices should be counter-clockwise
        top_tris = [
            (4, 6, 5),  # triangle 1: left → top-right → right (CCW from above)
            (4, 7, 6)   # triangle 2: left → top-left → top-right (CCW from above)
        ]
        indices.extend(top_tris)
        face_groups['top'] = [2, 3]
        
        # Front face (bottom edge closest to origin) - normal should point out in -Z
        # Reverse winding to point outward: was (0,1,5), (0,5,4), now (0,5,1), (0,4,5)
        front_tris = [
            (0, 5, 1),  # triangle 1
            (0, 4, 5)   # triangle 2
        ]
        indices.extend(front_tris)
        face_groups['front'] = [4, 5]
        
        # Back face - normal should point out in +Z
        # Reverse winding to point outward: was (2,3,7), (2,7,6), now (2,7,3), (2,6,7)
        back_tris = [
            (2, 7, 3),  # triangle 1
            (2, 6, 7)   # triangle 2
        ]
        indices.extend(back_tris)
        face_groups['back'] = [6, 7]
        
        # Right face - normal should point out in +X
        # Reverse winding to point outward: was (1,2,6), (1,6,5), now (1,6,2), (1,5,6)
        right_tris = [
            (1, 6, 2),  # triangle 1
            (1, 5, 6)   # triangle 2
        ]
        indices.extend(right_tris)
        face_groups['right'] = [8, 9]
        
        # Left face - normal should point out in -X
        # Reverse winding to point outward: was (3,0,4), (3,4,7), now (3,4,0), (3,7,4)
        left_tris = [
            (3, 4, 0),  # triangle 1
            (3, 7, 4)   # triangle 2
        ]
        indices.extend(left_tris)
        face_groups['left'] = [10, 11]
        
        # Add 'sides' group for convenience (all 4 vertical faces)
        face_groups['sides'] = [4, 5, 6, 7, 8, 9, 10, 11]
        
        # Add 'all' group for single-texture elements
        face_groups['all'] = list(range(12))
        
        return vertices, indices, face_groups
    
    def _rotate_corners(self, corners: list[tuple[float, float]], 
                       anchor: tuple[float, float], 
                       angle_degrees: float) -> list[tuple[float, float]]:
        """
        Rotate 2D corners around anchor point.
        
        Args:
            corners: List of (x, z) coordinates relative to anchor
            anchor: (x, z) anchor point
            angle_degrees: Rotation angle in degrees (counterclockwise)
            
        Returns:
            List of rotated (x, z) coordinates in world space
        """
        if angle_degrees == 0:
            # No rotation, just translate to anchor
            return [(anchor[0] + x, anchor[1] + z) for x, z in corners]
        
        # Convert to radians once for all corners
        angle_rad = math.radians(angle_degrees)
        
        # Use rotate_point utility for each corner (benefits from caching)
        rotated = [rotate_point(anchor, x, z, angle_rad) for x, z in corners]
        
        return rotated


# Cavity faces of a vessel, named like the box faces they are parallel to
VESSEL_INSIDE_FACES = ('inside_front', 'inside_back', 'inside_left', 'inside_right', 'inside_bottom')


class VesselGeometry3D(RectangularGeometry3D):
    """
    3D geometry of an open vessel (bathtub, basin, sink, pool): the element's box
    with a rectangular cavity open at the top.

    Uses the box properties (anchor_point, length, thickness, orientation_angle,
    v_anchor, height) and:
        - depth - depth of the cavity, measured down from the top
        - vessel_wall_thickness - thickness of the walls around the cavity

    Faces (``face_groups``):
        - ``front``, ``back``, ``left``, ``right``, ``bottom`` - outside of the box
        - ``top`` - the rim around the opening
        - ``inside_front``, ``inside_back``, ``inside_left``, ``inside_right`` - walls
          of the cavity, named after the outer face they are parallel to
        - ``inside_bottom`` - bottom of the cavity

    Every face has its own vertices (flat normals, independent UVs). Triangles are
    wound so that normals point out of the material: outwards for the outer faces
    and into the cavity for the inside faces (the player culls back faces).
    """

    _extra_faces = VESSEL_INSIDE_FACES
    # Faces have their own vertices; the exporter textures them face by face
    _planar_faces = True

    def generate_vertices_and_indices(self) -> tuple[list[tuple[float, float, float]],
                                                      list[tuple[int, int, int]],
                                                      dict[str, list[int]]]:
        """Generate the vessel geometry (5 outer faces, rim of 4 strips, 5 cavity faces)."""
        length_half, thickness_half, height_half = self._get_expansion_halves()
        wall = self.vessel_wall_thickness

        # Local frame: x along length, z along thickness, y up
        x0, x1 = -length_half, self.length + length_half
        z0, z1 = -thickness_half, self.thickness + thickness_half
        y0 = self.v_anchor - height_half
        y1 = self.v_anchor + self.height + height_half
        ix0, ix1 = wall, self.length - wall
        iz0, iz1 = wall, self.thickness - wall
        iy = self.v_anchor + self.height - self.depth

        vertices = []
        indices = []
        face_groups = {}

        def add_quad(name: str, corners: list[tuple[float, float, float]],
                     normal: tuple[float, float, float]) -> None:
            """Add a convex planar quad (local corners in order around it) facing ``normal``."""
            (ax_, ay, az), (bx, by, bz), (cx, cy, cz) = corners[:3]
            e1 = (bx - ax_, by - ay, bz - az)
            e2 = (cx - ax_, cy - ay, cz - az)
            cross = (e1[1] * e2[2] - e1[2] * e2[1],
                     e1[2] * e2[0] - e1[0] * e2[2],
                     e1[0] * e2[1] - e1[1] * e2[0])
            if sum(c * n for c, n in zip(cross, normal)) < 0:
                corners = corners[::-1]
            # Rotation around the vertical axis keeps the winding, so orient in the local frame
            rotated = self._rotate_corners([(x, z) for x, _, z in corners], self.anchor_point,
                                           self.orientation_angle)
            base = len(vertices)
            vertices.extend((wx, y, wz) for (wx, wz), (_, y, _) in zip(rotated, corners))
            face_groups.setdefault(name, []).extend([len(indices), len(indices) + 1])
            indices.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])

        # Outside of the box
        add_quad('bottom', [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0))
        add_quad('front', [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, -1))
        add_quad('back', [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1))
        add_quad('left', [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0))
        add_quad('right', [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], (1, 0, 0))

        # Rim: four trapezoids between the outer edge and the opening
        add_quad('top', [(x0, y1, z0), (x1, y1, z0), (ix1, y1, iz0), (ix0, y1, iz0)], (0, 1, 0))
        add_quad('top', [(x1, y1, z0), (x1, y1, z1), (ix1, y1, iz1), (ix1, y1, iz0)], (0, 1, 0))
        add_quad('top', [(x1, y1, z1), (x0, y1, z1), (ix0, y1, iz1), (ix1, y1, iz1)], (0, 1, 0))
        add_quad('top', [(x0, y1, z1), (x0, y1, z0), (ix0, y1, iz0), (ix0, y1, iz1)], (0, 1, 0))

        # Cavity: normals point into the cavity
        add_quad('inside_front', [(ix0, iy, iz0), (ix1, iy, iz0), (ix1, y1, iz0), (ix0, y1, iz0)], (0, 0, 1))
        add_quad('inside_back', [(ix0, iy, iz1), (ix1, iy, iz1), (ix1, y1, iz1), (ix0, y1, iz1)], (0, 0, -1))
        add_quad('inside_left', [(ix0, iy, iz0), (ix0, iy, iz1), (ix0, y1, iz1), (ix0, y1, iz0)], (1, 0, 0))
        add_quad('inside_right', [(ix1, iy, iz0), (ix1, iy, iz1), (ix1, y1, iz1), (ix1, y1, iz0)], (-1, 0, 0))
        add_quad('inside_bottom', [(ix0, iy, iz0), (ix1, iy, iz0), (ix1, iy, iz1), (ix0, iy, iz1)], (0, 1, 0))

        return vertices, indices, face_groups


class CircularGeometry3D(FaceTexturesMixin, Generate3DMixin):
    """
    3D geometry generation for circular elements (lamps, circular tables, columns).
    
    Generates a cylinder with configurable number of segments (default 16).
    Creates vertices for bottom and top circles, plus triangulated caps and side faces.
    
    Uses element properties:
        - anchor_point (x, z) - center point in 2D
        - diameter - circle diameter
        - v_anchor - Y coordinate of bottom
        - height - Y extent
        - circle_segments (optional) - number of segments for smoother/coarser circles

    Faces (``face_groups``): ``top`` and ``bottom`` (the caps) and ``side``. Their looks
    come from the element's ``textures`` structure (``CIRCULAR_SCHEMA``, see
    ``floor_planner.face_textures``), the class default ``_default_textures`` and the
    element type's ``.mtl`` file. The texture repeats every metre unless a scale is set.
    """
    
    CIRCLE_SEGMENTS = 16  # Default number of vertices around circle

    _face_schema = CIRCULAR_SCHEMA
    _default_textures = {'default': {'scale_meters': 1.0}}
    # The exporter projects the caps from above and wraps the texture around the side
    _cylindrical_faces = True
    
    def generate_vertices_and_indices(self) -> tuple[list[tuple[float, float, float]], 
                                                      list[tuple[int, int, int]], 
                                                      dict[str, list[int]]]:
        """Generate cylinder geometry with n-segment circles."""
        
        # Get expansion for z-fighting prevention.
        # For circular elements length_exp is used as the diameter expansion.
        if hasattr(self, '_get_3d_expansion'):
            diameter_exp, _, _ = self._get_3d_expansion()
        elif hasattr(self, '_get_geometric_offset'):
            diameter_exp = self._get_geometric_offset()
        else:
            diameter_exp = 0.0

        center_x, center_z = self.anchor_point
        # Apply expansion to radius (makes cylinder slightly larger/smaller)
        radius = (self.diameter + diameter_exp) / 2
        
        # Use element-specific segments if provided, otherwise use class default
        segments = getattr(self, 'circle_segments', self.CIRCLE_SEGMENTS)
        
        # Clamp segments to reasonable range (3 minimum for a shape, 64 maximum for performance)
        segments = max(3, min(64, segments))
        
        vertices = []
        
        # Generate bottom circle vertices (Y = v_anchor)
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = center_x + radius * math.cos(angle)
            z = center_z + radius * math.sin(angle)
            vertices.append((x, self.v_anchor, z))
        
        # Generate top circle vertices (Y = v_anchor + height)
        for i in range(segments):
            angle = 2 * math.pi * i / segments
            x = center_x + radius * math.cos(angle)
            z = center_z + radius * math.sin(angle)
            vertices.append((x, self.v_anchor + self.height, z))
        
        # Add center vertices for cap triangulation
        # Bottom center
        vertices.append((center_x, self.v_anchor, center_z))
        bottom_center_idx = len(vertices) - 1
        
        # Top center
        vertices.append((center_x, self.v_anchor + self.height, center_z))
        top_center_idx = len(vertices) - 1
        
        # Generate triangle indices
        indices = []
        face_groups = {}
        triangle_idx = 0
        
        # Bottom cap triangles (fan from center).
        # Vertices go CCW from above, so (center, next_i, i) produces a +Y normal (inward).
        # Reverse to (center, i, next_i) for outward -Y normal.
        bottom_tris = []
        for i in range(segments):
            next_i = (i + 1) % segments
            indices.append((bottom_center_idx, i, next_i))
            bottom_tris.append(triangle_idx)
            triangle_idx += 1
        face_groups['bottom'] = bottom_tris
        
        # Top cap triangles (fan from center).
        # (center, top[i], top[next_i]) produces a -Y normal (inward).
        # Reverse to (center, top[next_i], top[i]) for outward +Y normal.
        top_tris = []
        for i in range(segments):
            next_i = (i + 1) % segments
            indices.append((top_center_idx, segments + next_i, segments + i))
            top_tris.append(triangle_idx)
            triangle_idx += 1
        face_groups['top'] = top_tris
        
        # Side faces (2 triangles per segment)
        # Winding is CCW when viewed from outside (outward normals).
        # Vertices go CCW from above, so from outside the cylinder the quad is:
        #   bottom[i] (left), bottom[next] (right), top[next] (top-right), top[i] (top-left)
        # CCW from outside: bottom[i] → top[next] → bottom[next]  (tri 1)
        #                   bottom[i] → top[i]    → top[next]     (tri 2)
        sides_tris = []
        for i in range(segments):
            next_i = (i + 1) % segments
            
            # Triangle 1: bottom[i], top[next], bottom[next]  (CCW from outside)
            indices.append((i, segments + next_i, next_i))
            sides_tris.append(triangle_idx)
            triangle_idx += 1
            
            # Triangle 2: bottom[i], top[i], top[next]  (CCW from outside)
            indices.append((i, segments + i, segments + next_i))
            sides_tris.append(triangle_idx)
            triangle_idx += 1
        
        face_groups['side'] = sides_tris
        face_groups['all'] = list(range(len(indices)))
        
        return vertices, indices, face_groups

def _add_roof_inner_surface(
    vertices: list[tuple[float, float, float]],
    indices: list[tuple[int, int, int]],
    face_groups: dict[str, list[int]],
    y_shift: float = 0.4,
    underside: list[tuple[float, float, float]] | None = None,
) -> tuple[list[tuple[float, float, float]],
           list[tuple[int, int, int]],
           dict[str, list[int]]]:  # noqa: E501
    """
    Build a thick roof shell from inner (underside/ceiling) surface vertices.

    Input ``vertices`` sit at ``v_anchor`` — the inner surface visible from
    inside the building.  This function creates the outer (weather-facing)
    surface by shifting every vertex **vertically** upward by ``y_shift``.

    ``underside`` (optional, same length and order as ``vertices``) moves the
    inner surface to other vertices (``inner_height``: a flatter or steeper
    ceiling, e.g. a scissor truss); the outer surface still comes from
    ``vertices``.  The triangles and closing strips are the same.

    The perpendicular distance between the two parallel slope planes equals
    ``y_shift * cos(slope_angle)``.  Each geometry class therefore computes
    ``y_shift = roof_thickness / cos(slope_angle)`` so the shell is exactly
    ``roof_thickness`` thick regardless of slope steepness.

    With a pure vertical shift, all octants whose inner apices share the same
    (plan_x, height, plan_z) will have outer apices at the same position too,
    so they continue to meet at the peak.

    Vertex layout in the returned array::

        0 … n-1    outer surface  (inner + y_shift, original winding)
        n … 2n-1   inner surface  (``underside`` or the input, reversed winding)

    The input ``face_groups`` name the slopes (``slope_side_a``, ``slope_front``,
    ``slope``, ...); their triangle indices address the outer surface and are
    kept.  The returned ``face_groups`` add:

        ``slopes``     all outer-surface triangles
        ``underside``  the inner surface (the ceiling seen from inside)
        ``edges``      the closing strips between outer and inner surface
        ``all``        every triangle

    Every triangle belongs to exactly one face (a slope, ``underside`` or ``edges``).
    """
    n = len(vertices)
    outer_verts = [(x, y + y_shift, z) for (x, y, z) in vertices]
    inner_indices = [
        (i0 + n, i2 + n, i1 + n)   # reversed winding → inward normals
        for (i0, i1, i2) in indices
    ]

    # ── Closing strips: connect outer perimeter to inner perimeter ────────────
    # A boundary edge is a directed half-edge (a→b) whose reverse (b→a) does
    # not appear in any triangle.  For each such edge we add a quad strip
    # (two triangles) bridging the outer and inner surfaces.
    #
    # Winding for the strip, viewed from outside the eave (outward normal):
    #   For boundary edge a→b on the outer CCW surface:
    #   tri1: (a, b, n+b)   — outer_a, outer_b, inner_b
    #   tri2: (a, n+b, n+a) — outer_a, inner_b, inner_a
    half_edges: set[tuple[int, int]] = set()
    for i0, i1, i2 in indices:
        half_edges.add((i0, i1))
        half_edges.add((i1, i2))
        half_edges.add((i2, i0))

    strip_indices: list[tuple[int, int, int]] = []
    for a, b in half_edges:
        if (b, a) not in half_edges:
            # Correct outward-facing winding for the closing quad (outer_a →
            # inner_a → inner_b → outer_b, CCW from outside):
            strip_indices.append((a, n + a, n + b))
            strip_indices.append((a, n + b, b))

    new_vertices  = outer_verts + list(vertices if underside is None else underside)
    new_indices   = list(indices) + inner_indices + strip_indices

    outer_count = len(indices)
    inner_start = outer_count
    strip_start = inner_start + len(inner_indices)
    new_face_groups = {k: list(v) for k, v in face_groups.items()}
    new_face_groups['slopes'] = list(range(outer_count))
    new_face_groups['underside'] = list(range(inner_start, strip_start))
    new_face_groups['edges'] = list(range(strip_start, len(new_indices)))
    new_face_groups['all'] = list(range(len(new_indices)))

    return new_vertices, new_indices, new_face_groups


def _split_octant_at_eave(vertices, indices, w, x, z, ext, y_eave, left) -> dict[int, int]:
    """
    Split an octant triangle (v0 tip, v1 extended eave midpoint, v2 extended
    eave corner) along the footprint eave (plan z = ``z``, height ``y_eave``).

    Adds the footprint eave midpoint and the point where the hip edge (tip →
    extended corner) crosses that line, replaces ``indices`` (in place) by the
    inner triangle plus the overhang band, and returns the overhang mapping.
    """
    hip_x = (x + ext) * z / (z + ext)          # hip edge at plan z = z
    m, h = len(vertices), len(vertices) + 1
    vertices += [(p[0], y_eave, p[1]) for p in (w(0, z), w(-hip_x if left else hip_x, z))]
    if left:
        indices[:] = [(0, h, m), (m, 2, 1), (m, h, 2)]
    else:
        indices[:] = [(0, m, h), (m, 1, 2), (m, 2, h)]
    return {1: m, 2: h}


class _RoofShellGeometry3D(Generate3DMixin):
    """
    Shared shell of the roof geometries: the outer (weather) surface and the
    underside, ``roof_thickness`` apart (vertically) at the low line.

    Subclasses build the roof surface for a given rise in ``_roof_surface``.
    The outer surface is that surface for ``height``, shifted up by
    ``roof_thickness``; the underside is the surface for ``inner_height``
    (default ``height``, i.e. parallel to the outer surface).  Both run through
    the low line of the footprint at ``v_anchor`` (the eave, or the valley of
    an internal octant; the outer one ``roof_thickness`` higher), so
    ``inner_height`` changes only the angle of the underside.

    Eave extensions (overhangs) bend the underside: when ``inner_height``
    differs from ``height``, the slopes are split at the eave line of the
    footprint (``bend``) and the underside of the overhang runs parallel to the
    outer surface, from the underside's eave line outwards.  Without
    ``inner_height`` (or equal to ``height``) the geometry is not split.

    Uses element properties: ``height``, ``inner_height`` (optional, any value),
    ``roof_thickness`` and those of the subclass.
    """

    def _roof_surface(
        self,
        rise: float,
        bend: bool = False,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]],
               dict[int, int]]:
        """
        Roof surface rising ``rise`` above ``v_anchor``.

        Returns the vertices, triangles, slope face groups and the overhang:
        each vertex outside the footprint (of an eave extension) mapped to a
        vertex on the eave line of the footprint.  With ``bend`` the slopes
        with an extension are split along that eave line (extra vertices), so
        the underside can bend there; the outer surface stays one plane per slope.
        """
        raise NotImplementedError

    def generate_vertices_and_indices(
        self,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]]]:
        inner_height = getattr(self, 'inner_height', None)
        bend = inner_height is not None and inner_height != self.height
        vertices, indices, face_groups, overhang = self._roof_surface(self.height, bend)
        underside = None
        if inner_height is not None:
            underside = self._roof_surface(inner_height, bend)[0]
            # Overhang: parallel to the outer surface, hanging from the underside's eave line
            for i, j in overhang.items():
                dy = underside[j][1] - vertices[j][1]
                underside[i] = (vertices[i][0], vertices[i][1] + dy, vertices[i][2])

        # Use a flat vertical y_shift equal to roof_thickness.
        # This guarantees that any two pieces sharing an inner vertex (same
        # v_anchor + height) will also share the same outer vertex, keeping
        # ridge/apex junctions watertight even when adjacent pieces have
        # different slope angles.
        thickness = getattr(self, 'roof_thickness', 0.4) or 0.4
        return _add_roof_inner_surface(vertices, indices, face_groups, thickness, underside)


class GableRoofGeometry3D(_RoofShellGeometry3D):
    """
    3D geometry for a gable roof.

    Only the two sloping planes — no gable-end triangles.
    Ridge runs along the longer plan dimension (or X when square).

    Extensions (extension_a / extension_b) extend the slope planes beyond the
    footprint while preserving the original slope angle: the eave height drops
    below v_anchor by (extension × slope_rate).

    Uses element properties:
        - anchor_point (x, z) - bottom-left corner in 2D floor plan
        - x_axis_size, z_axis_size, orientation_angle
        - v_anchor, height
        - extension_a, extension_b  (optional, default 0)
    """

    def _roof_surface(
        self,
        rise: float,
        bend: bool = False,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]],
               dict[int, int]]:

        x = self.x_axis_size
        z = self.z_axis_size
        y0 = self.v_anchor
        y1 = self.v_anchor + rise
        ax0, az0 = self.anchor_point
        angle_rad = math.radians(self.orientation_angle if self.orientation_angle  else 0)
        ext_a = getattr(self, 'extension_a', 0) or 0
        ext_b = getattr(self, 'extension_b', 0) or 0

        def w(lx, lz):
            return rotate_point((ax0, az0), lx, lz, angle_rad)

        if (self.orientation_angle is not None) or x >= z:
            # If orientation_angle is specified always assume to draw as if the ridge was along X, no automation
            # Ridge along X; slopes rise from z=0 and z=z toward z=z/2
            slope_rate = rise / (z / 2)  # height-drop per metre of horizontal extension

            y_a = y0 - ext_a * slope_rate   # front eave y (below y0 when extended)
            y_b = y0 - ext_b * slope_rate   # back  eave y

            c0e = w(0, -ext_a)     # front-left  eave (plan z = -ext_a)
            c1e = w(x, -ext_a)     # front-right eave
            c2e = w(x, z + ext_b)  # back-right  eave (plan z = z + ext_b)
            c3e = w(0, z + ext_b)  # back-left   eave
            r0  = w(0, z / 2)      # left  ridge end
            r1  = w(x, z / 2)      # right ridge end

            vertices = [
                (c0e[0], y_a, c0e[1]),   # v0  front-left  eave
                (c1e[0], y_a, c1e[1]),   # v1  front-right eave
                (c2e[0], y_b, c2e[1]),   # v2  back-right  eave
                (c3e[0], y_b, c3e[1]),   # v3  back-left   eave
                (r0[0],  y1,  r0[1]),    # v4  left  ridge
                (r1[0],  y1,  r1[1]),    # v5  right ridge
            ]
            side_a = [(0, 4, 5), (0, 5, 1)]   # front slope
            side_b = [(2, 5, 3), (3, 5, 4)]   # back  slope
            overhang = {}
            if bend and ext_a:
                # Split the front slope along the footprint eave (plan z = 0): f0, f1
                f0, f1 = len(vertices), len(vertices) + 1
                vertices += [(p[0], y0, p[1]) for p in (w(0, 0), w(x, 0))]
                side_a = [(f0, 4, 5), (f0, 5, f1), (0, f0, f1), (0, f1, 1)]
                overhang.update({0: f0, 1: f1})
            if bend and ext_b:
                # Split the back slope along the footprint eave (plan z = z): f2, f3
                f2, f3 = len(vertices), len(vertices) + 1
                vertices += [(p[0], y0, p[1]) for p in (w(x, z), w(0, z))]
                side_b = [(f2, 5, f3), (f3, 5, 4), (2, f2, f3), (2, f3, 3)]
                overhang.update({2: f2, 3: f3})
        else:
            # Ridge along Z; slopes rise from x=0 and x=x toward x=x/2
            slope_rate = rise / (x / 2)

            y_a = y0 - ext_a * slope_rate   # left  eave y
            y_b = y0 - ext_b * slope_rate   # right eave y

            c0e = w(-ext_a,    0)   # front-left  eave (plan x = -ext_a)
            c1e = w(x + ext_b, 0)   # front-right eave
            c2e = w(x + ext_b, z)   # back-right  eave
            c3e = w(-ext_a,    z)   # back-left   eave
            r0  = w(x / 2, 0)       # front ridge end
            r1  = w(x / 2, z)       # back  ridge end

            vertices = [
                (c0e[0], y_a, c0e[1]),   # v0  front-left  eave
                (c1e[0], y_b, c1e[1]),   # v1  front-right eave
                (c2e[0], y_b, c2e[1]),   # v2  back-right  eave
                (c3e[0], y_a, c3e[1]),   # v3  back-left   eave
                (r0[0],  y1,  r0[1]),    # v4  front ridge
                (r1[0],  y1,  r1[1]),    # v5  back  ridge
            ]
            side_a = [(0, 3, 5), (0, 5, 4)]   # left  slope
            side_b = [(1, 4, 5), (1, 5, 2)]   # right slope
            overhang = {}
            if bend and ext_a:
                # Split the left slope along the footprint eave (plan x = 0): f0, f3
                f0, f3 = len(vertices), len(vertices) + 1
                vertices += [(p[0], y0, p[1]) for p in (w(0, 0), w(0, z))]
                side_a = [(f0, f3, 5), (f0, 5, 4), (0, 3, f3), (0, f3, f0)]
                overhang.update({0: f0, 3: f3})
            if bend and ext_b:
                # Split the right slope along the footprint eave (plan x = x): f1, f2
                f1, f2 = len(vertices), len(vertices) + 1
                vertices += [(p[0], y0, p[1]) for p in (w(x, 0), w(x, z))]
                side_b = [(f1, 4, 5), (f1, 5, f2), (1, f1, f2), (1, f2, 2)]
                overhang.update({1: f1, 2: f2})

        # Side a = the z=0 (ridge along X) or x=0 (ridge along Z) slope, extended
        # by extension_a; side b = the opposite slope (extension_b)
        indices = side_a + side_b
        face_groups = {
            'slope_side_a': list(range(len(side_a))),
            'slope_side_b': list(range(len(side_a), len(indices))),
        }

        return vertices, indices, face_groups, overhang


class SingleSlopeRoofGeometry3D(_RoofShellGeometry3D):
    """
    3D geometry for a single-slope (mono-pitch / lean-to) roof.

    One rectangular sloping plane only — no gable end caps.
    The low eave runs along plan-z=0, the high eave along plan-z=z_axis_size.

    ``extension`` extends the slope plane beyond the footprint in the downhill
    direction while preserving the slope angle: the extended eave y-coordinate
    drops below v_anchor by (extension × slope_rate).

    Uses element properties:
        - anchor_point, x_axis_size, z_axis_size, orientation_angle
        - v_anchor, height
        - extension  (optional, default 0)
    """

    def _roof_surface(
        self,
        rise: float,
        bend: bool = False,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]],
               dict[int, int]]:

        x  = self.x_axis_size
        z  = self.z_axis_size
        y1 = self.v_anchor + rise   # high eave
        ax0, az0 = self.anchor_point
        angle_rad = math.radians(self.orientation_angle)
        ext = getattr(self, 'extension', 0) or 0

        # Slope rate: height drop per metre of horizontal extension
        slope_rate = rise / z if z else 0
        y_low = self.v_anchor - ext * slope_rate   # extended low eave y

        def w(lx, lz):
            return rotate_point((ax0, az0), lx, lz, angle_rad)

        le0 = w(0, -ext)   # low-left  (extended in plan)
        le1 = w(x, -ext)   # low-right (extended in plan)
        he0 = w(0, z)      # high-left
        he1 = w(x, z)      # high-right

        vertices = [
            (le0[0], y_low, le0[1]),   # v0 low-left
            (le1[0], y_low, le1[1]),   # v1 low-right
            (he1[0], y1,    he1[1]),   # v2 high-right
            (he0[0], y1,    he0[1]),   # v3 high-left
        ]

        indices = [
            (0, 2, 1),   # slope tri 1
            (0, 3, 2),   # slope tri 2
        ]
        overhang = {}
        if bend and ext:
            # Split along the footprint's low eave (plan z = 0): f0, f1
            f0, f1 = len(vertices), len(vertices) + 1
            vertices += [(p[0], self.v_anchor, p[1]) for p in (w(0, 0), w(x, 0))]
            indices = [(f0, 2, f1), (f0, 3, 2), (0, f0, f1), (0, f1, 1)]
            overhang = {0: f0, 1: f1}
        face_groups = {'slope': list(range(len(indices)))}

        return vertices, indices, face_groups, overhang


class HippedRoofOctantGeometry3D(_RoofShellGeometry3D):
    """
    3D geometry for a true 1/8th pyramid octant.

    A pyramid cut along all 4 axes of symmetry (2 cardinal + 2 diagonal) yields
    8 equal right-triangle pieces — octants.  Each is a triangular slope whose
    base edge runs from an edge-midpoint to the adjacent base corner.

    Local layout (orientation_angle=0, pointing in +z direction):

        apex (0, 0)  ← anchor_point / rotation pivot (high: v_anchor+height)
            |
            |  z_axis_size
            |
        midpoint (0, z)          eave midpoint (on main axis)

    Right variant (_octant_left=False):  corner at (+x_axis_size, z_axis_size)
    Left  variant (_octant_left=True):   corner at (-x_axis_size, z_axis_size)

    For a square pyramid with half-span d, use x_axis_size = z_axis_size = d.
    Combine 4 right + 4 left at 0°/90°/180°/270° to form the full pyramid.

    The 3D apex sits at (anchor_x, v_anchor+height, anchor_z); the two eave
    vertices sit at v_anchor.  Both 2D and 3D rotation pivot is anchor_point.
    """

    # Set by subclass: True = corner is to the LEFT, False = to the RIGHT
    _octant_left: bool = False

    def _roof_surface(
        self,
        rise: float,
        bend: bool = False,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]],
               dict[int, int]]:

        x   = self.x_axis_size   # lateral offset from midpoint to corner
        z   = self.z_axis_size   # depth from apex to eave
        ext = getattr(self, 'extension', 0) or 0
        y0  = self.v_anchor
        y1  = self.v_anchor + rise
        ax0, az0 = self.anchor_point
        angle_rad = math.radians(self.orientation_angle)

        # Slope preserving: eave drops by (extension × slope_rate) below v_anchor
        slope_rate = rise / z if z else 0
        y_eave = y0 - ext * slope_rate
        z_eave = z + ext   # plan depth of the (optionally extended) eave

        def w(lx, lz):
            return rotate_point((ax0, az0), lx, lz, angle_rad)

        tip    = w(0,                                         0)       # apex plan projection
        mid    = w(0,                                         z_eave)  # eave midpoint (on main axis)
        corner = w(-(x + ext) if self._octant_left else x + ext,
                                                         z_eave)  # eave corner (diagonal move)

        vertices = [
            (tip[0],    y1,     tip[1]),     # v0 — apex    (high)
            (mid[0],    y_eave, mid[1]),     # v1 — midpoint (low)
            (corner[0], y_eave, corner[1]),  # v2 — corner  (low)
        ]

        # Winding chosen so the outward normal points upward and away from the
        # pyramid interior.  Verified analytically:
        #   Right: (v1−v0)×(v2−v0) = (0, d², hd) — up + outward ✓
        #   Left:  (v2−v0)×(v1−v0) = (0, d², hd) — same ✓
        if self._octant_left:
            indices = [(0, 2, 1)]
        else:
            indices = [(0, 1, 2)]
        overhang = _split_octant_at_eave(vertices, indices, w, x, z, ext, y0,
                                         self._octant_left) if bend and ext else {}

        face_groups = {'slope': list(range(len(indices)))}

        return vertices, indices, face_groups, overhang


class HippedInternalOctantGeometry3D(_RoofShellGeometry3D):
    """
    3D geometry for a 1/8th inverted-pyramid octant — the dual of
    HippedRoofOctantGeometry3D.  Models the inside (valley) corner of a
    complex roof, such as the interior corner of an L-shaped building or
    a patio roof that drains toward a central valley.

    The anchor_point is the **valley** (the lowest point / rotation pivot),
    mirroring how the external octant's anchor_point is the apex.

    Local layout (orientation_angle=0, pointing in +z direction):

        valley (0, 0)  ← anchor_point / rotation pivot (low: v_anchor)
            |
            |  z_axis_size
            |
        midpoint (0, z)          eave midpoint (on main axis, HIGH)

    Right variant (_octant_left=False):  corner at (+x_axis_size, z_axis_size) HIGH
    Left  variant (_octant_left=True):   corner at (-x_axis_size, z_axis_size) HIGH

    The same plan-view triangle tiles the area as with external octants:
    combine 4 right + 4 left at 0°/90°/180°/270° (all at the same centre
    valley point) to form a complete inverted pyramid (drain-to-centre patio
    roof).
    """

    _octant_left: bool = False

    def _roof_surface(
        self,
        rise: float,
        bend: bool = False,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]],
               dict[int, int]]:

        x   = self.x_axis_size   # lateral offset from midpoint to corner
        z   = self.z_axis_size   # depth from valley to eave
        ext = getattr(self, 'extension', 0) or 0
        y0  = self.v_anchor              # LOW (valley)
        y1  = self.v_anchor + rise  # HIGH (eave, no extension)
        ax0, az0 = self.anchor_point
        angle_rad = math.radians(self.orientation_angle)

        # Slope-preserving extension: eave edge rises above v_anchor+height
        slope_rate = rise / z if z else 0
        y_eave = y1 + ext * slope_rate   # eave rises with extension
        z_eave = z + ext
        x_eave = x + ext

        def w(lx, lz):
            return rotate_point((ax0, az0), lx, lz, angle_rad)

        tip    = w(0, 0)                                               # valley (LOW)
        mid    = w(0,  z_eave)                                         # eave midpoint (HIGH)
        corner = w(-(x_eave) if self._octant_left else x_eave,
                     z_eave)                                           # eave corner (HIGH)

        vertices = [
            (tip[0],    y0,      tip[1]),    # v0 — valley (LOW)
            (mid[0],    y_eave,  mid[1]),    # v1 — mid eave (HIGH)
            (corner[0], y_eave,  corner[1]), # v2 — corner eave (HIGH)
        ]

        # Winding so that the outward normal points upward and inward (toward
        # the valley centre).  Verified analytically:
        #   Right (0,1,2): (v1−v0)×(v2−v0) = (0, xz, −hx) — up + inward ✓
        #   Left  (0,2,1): (v2−v0)×(v1−v0) = (0, xz, −hx) — same ✓
        if self._octant_left:
            indices = [(0, 2, 1)]
        else:
            indices = [(0, 1, 2)]
        overhang = _split_octant_at_eave(vertices, indices, w, x, z, ext, y1,
                                         self._octant_left) if bend and ext else {}

        face_groups = {'slope': list(range(len(indices)))}

        return vertices, indices, face_groups, overhang


class HalfGableEndGeometry3D(RectangularGeometry3D):
    """
    3D geometry for half of a gable end wall: a prism with a right-triangle
    cross-section that fills one half of the triangle under a gable roof.

    Uses the wall properties (anchor_point, length, thickness, orientation_angle,
    v_anchor, height).  In the wall's local frame (x along ``length``, z along
    ``thickness``, y up) the wall is 0 high at x = 0 (the anchor, where the
    roof slope starts rising) and ``height`` high at x = ``length`` (the ridge).

    Faces (``face_groups``, named like the faces of a wall box):
        - ``front`` / ``back`` - the triangular faces at z = 0 / z = thickness
        - ``right`` - the vertical rectangle under the ridge (x = length)
        - ``bottom`` - the base rectangle
        - ``top`` - the sloped rectangle under the roof

    Every face has its own vertices (flat normals, independent UVs), so the
    faces accept per-face ``textures`` like a wall.
    """

    # Faces have their own vertices; the exporter textures them face by face
    _planar_faces = True

    def generate_vertices_and_indices(self) -> tuple[list[tuple[float, float, float]],
                                                      list[tuple[int, int, int]],
                                                      dict[str, list[int]]]:
        """Generate the half-gable prism (2 triangles, 3 rectangles)."""
        x1 = self.length
        z1 = self._get_3d_thickness()
        y0 = self.v_anchor
        y1 = self.v_anchor + self.height

        vertices = []
        indices = []
        face_groups = {}

        # Centroid of the prism (local).  Faces are oriented away from it, so the
        # mesh stays outward-facing for any sign of length / thickness / height
        # (e.g. a negative ``length`` computed from YAML expressions).
        centroid = (2 * x1 / 3, y0 + (y1 - y0) / 3, z1 / 2)

        def add_face(name: str, corners: list[tuple[float, float, float]]) -> None:
            """Add a convex planar polygon (local corners in order) facing away from the prism centroid."""
            (ax_, ay, az), (bx, by, bz), (cx, cy, cz) = corners[:3]
            e1 = (bx - ax_, by - ay, bz - az)
            e2 = (cx - ax_, cy - ay, cz - az)
            cross = (e1[1] * e2[2] - e1[2] * e2[1],
                     e1[2] * e2[0] - e1[0] * e2[2],
                     e1[0] * e2[1] - e1[1] * e2[0])
            n = len(corners)
            face_center = tuple(sum(c[i] for c in corners) / n for i in range(3))
            outward = tuple(f - c for f, c in zip(face_center, centroid))
            if sum(c * o for c, o in zip(cross, outward)) < 0:
                corners = corners[::-1]
            # Rotation around the vertical axis keeps the winding, so orient in the local frame
            rotated = self._rotate_corners([(x, z) for x, _, z in corners], self.anchor_point,
                                           self.orientation_angle)
            base = len(vertices)
            vertices.extend((wx, y, wz) for (wx, wz), (_, y, _) in zip(rotated, corners))
            for k in range(1, len(corners) - 1):
                face_groups.setdefault(name, []).append(len(indices))
                indices.append((base, base + k, base + k + 1))

        add_face('front', [(0, y0, 0), (x1, y0, 0), (x1, y1, 0)])
        add_face('back', [(0, y0, z1), (x1, y0, z1), (x1, y1, z1)])
        add_face('right', [(x1, y0, 0), (x1, y0, z1), (x1, y1, z1), (x1, y1, 0)])
        add_face('bottom', [(0, y0, 0), (x1, y0, 0), (x1, y0, z1), (0, y0, z1)])
        add_face('top', [(0, y0, 0), (x1, y1, 0), (x1, y1, z1), (0, y0, z1)])

        return vertices, indices, face_groups


class GreenhouseGeometry3D(Generate3DMixin):
    """
    3D geometry for a greenhouse: four glass walls plus a gable glass roof.

    The walls extend from v_anchor to v_anchor + height.
    The gable roof apex sits at v_anchor + height + roof_height.
    The ridge runs along the longer plan dimension (x_axis_size when x >= z).

    Uses element properties:
        - anchor_point, x_axis_size, z_axis_size, orientation_angle
        - v_anchor, height          (wall base and wall height)
        - roof_height               (additional height from wall-top to ridge apex)

    Face groups:
        'walls'  – 8 triangles (4 wall quads)
        'roof'   – 6 triangles (2 slopes + 2 gable ends)
        'all'    – all 14 triangles
    """

    def generate_vertices_and_indices(
        self,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]]]:

        x   = self.x_axis_size
        z   = self.z_axis_size
        y0  = self.v_anchor            # bottom of walls
        y1  = self.v_anchor + self.height  # top of walls / base of roof
        rh  = getattr(self, 'roof_height', 1.2) or 1.2
        y2  = y1 + rh                  # roof apex
        ax0, az0 = self.anchor_point
        angle_rad = math.radians(self.orientation_angle)

        def w(lx, lz):
            return rotate_point((ax0, az0), lx, lz, angle_rad)

        c0 = w(0, 0);  c1 = w(x, 0);  c2 = w(x, z);  c3 = w(0, z)

        # v0-v3: base corners (y0), v4-v7: wall-top corners (y1)
        vertices = [
            (c0[0], y0, c0[1]),   # v0  base  front-left
            (c1[0], y0, c1[1]),   # v1  base  front-right
            (c2[0], y0, c2[1]),   # v2  base  back-right
            (c3[0], y0, c3[1]),   # v3  base  back-left
            (c0[0], y1, c0[1]),   # v4  wall-top front-left
            (c1[0], y1, c1[1]),   # v5  wall-top front-right
            (c2[0], y1, c2[1]),   # v6  wall-top back-right
            (c3[0], y1, c3[1]),   # v7  wall-top back-left
        ]

        # Ridge vertices v8, v9
        if x >= z:
            r0 = w(0, z / 2);  r1 = w(x, z / 2)   # ridge along x
        else:
            r0 = w(x / 2, 0);  r1 = w(x / 2, z)   # ridge along z
        vertices.append((r0[0], y2, r0[1]))   # v8
        vertices.append((r1[0], y2, r1[1]))   # v9

        indices: list[tuple[int, int, int]] = []
        face_groups: dict[str, list[int]] = {}

        # ─── Walls (8 triangles, same winding as RectangularGeometry3D) ──────
        # Front (-z), Back (+z), Left (-x), Right (+x)
        wall_tris = [
            (0, 5, 1), (0, 4, 5),   # front wall
            (2, 7, 3), (2, 6, 7),   # back wall
            (3, 4, 0), (3, 7, 4),   # left wall
            (1, 6, 2), (1, 5, 6),   # right wall
        ]
        indices.extend(wall_tris)
        face_groups['walls'] = list(range(len(wall_tris)))

        # ─── Roof (6 triangles) ──────────────────────────────────────────────
        if x >= z:
            # Ridge along x (at z_mid); v8=left ridge, v9=right ridge
            # Front slope faces –z/up, back slope faces +z/up,
            # gable ends face ±x.
            roof_tris = [
                (4, 8, 9), (4, 9, 5),   # front slope  (–z / up)
                (6, 9, 7), (7, 9, 8),   # back slope   (+z / up)
                (4, 7, 8),              # left  gable end (–x)
                (5, 9, 6),              # right gable end (+x)
            ]
        else:
            # Ridge along z (at x_mid); v8=front ridge, v9=back ridge
            roof_tris = [
                (4, 7, 9), (4, 9, 8),   # left slope  (–x / up)
                (5, 8, 9), (5, 9, 6),   # right slope (+x / up)
                (4, 8, 5),              # front gable end (–z)
                (7, 6, 9),              # back  gable end (+z)
            ]
        i0 = len(indices)
        indices.extend(roof_tris)
        face_groups['roof'] = list(range(i0, i0 + len(roof_tris)))

        face_groups['all'] = list(range(len(indices)))
        return vertices, indices, face_groups


class HippedRoofGeometry3D(_RoofShellGeometry3D):
    """
    3D geometry for a hipped roof.

    All four sides slope toward the centre.  When the plan is square the roof
    degenerates to a pyramid (single apex).  When the plan is rectangular, a
    short ridge runs along the longer dimension and four trapezoidal/triangular
    hip faces slope down to the eaves.  No bottom face.

    Uses the same element properties as GableRoofGeometry3D.
    """

    _RIDGE_MIN = 0.05   # treat ridge as pyramid when shorter than this (m)

    def _roof_surface(
        self,
        rise: float,
        bend: bool = False,
    ) -> tuple[list[tuple[float, float, float]],
               list[tuple[int, int, int]],
               dict[str, list[int]],
               dict[int, int]]:
        """Generate hipped roof geometry, no bottom."""

        x = self.x_axis_size
        z = self.z_axis_size
        y0 = self.v_anchor
        y1 = self.v_anchor + rise
        ax0, az0 = self.anchor_point
        angle_rad = math.radians(self.orientation_angle)

        def w(lx, lz):
            return rotate_point((ax0, az0), lx, lz, angle_rad)

        # Four base corners (shared by all cases)
        c0 = w(0, 0)
        c1 = w(x, 0)
        c2 = w(x, z)
        c3 = w(0, z)

        base_verts = [
            (c0[0], y0, c0[1]),   # v0
            (c1[0], y0, c1[1]),   # v1
            (c2[0], y0, c2[1]),   # v2
            (c3[0], y0, c3[1]),   # v3
        ]

        if x >= z:
            hip_depth = z / 2
            ridge_len  = x - 2 * hip_depth      # = x - z
        else:
            hip_depth = x / 2
            ridge_len  = z - 2 * hip_depth      # = z - x

        if ridge_len < self._RIDGE_MIN:
            # ── Pyramid ──────────────────────────────────────────────────
            apex = w(x / 2, z / 2)
            vertices = base_verts + [(apex[0], y1, apex[1])]  # v4 = apex

            # Four triangular faces (outward normals away from interior)
            # Front  (plan-z=0): v0, v1, apex
            # Right  (plan-x=x): v1, v2, apex
            # Back   (plan-z=z): v2, v3, apex
            # Left   (plan-x=0): v3, v0, apex
            # Wound so the normals point up and out (as the elongated case); the
            # order (base, base, apex) would point them down into the roof.
            indices = [
                (0, 4, 1),   # front
                (1, 4, 2),   # right
                (2, 4, 3),   # back
                (3, 4, 0),   # left
            ]
            face_groups = {
                'slope_front': [0], 'slope_right': [1], 'slope_back': [2], 'slope_left': [3],
            }
        else:
            # ── True hipped (elongated) ───────────────────────────────────
            if x >= z:
                # Ridge runs along X; hip triangles at left and right ends
                rx0 = hip_depth          # ridge start x
                rx1 = x - hip_depth      # ridge end   x
                r0 = w(rx0, z / 2)
                r1 = w(rx1, z / 2)
            else:
                # Ridge runs along Z; hip triangles at front and back ends
                rz0 = hip_depth
                rz1 = z - hip_depth
                r0 = w(x / 2, rz0)
                r1 = w(x / 2, rz1)

            # v0–v3: base, v4: near ridge end, v5: far ridge end
            vertices = base_verts + [
                (r0[0], y1, r0[1]),   # v4
                (r1[0], y1, r1[1]),   # v5
            ]

            if x >= z:
                # Ridge along X
                # Front slope  (plan-z=0): trapezoid v0–v1–v5–v4
                # Back slope   (plan-z=z): trapezoid v3–v4–v5–v2
                # Left hip     (plan-x=0): triangle  v0–v3–v4
                # Right hip    (plan-x=x): triangle  v1–v5–v2
                indices = [
                    (0, 4, 5), (0, 5, 1),   # front slope
                    (2, 5, 3), (3, 5, 4),   # back slope
                    (0, 3, 4),              # left  hip
                    (1, 5, 2),              # right hip
                ]
                face_groups = {
                    'slope_front': [0, 1],
                    'slope_back':  [2, 3],
                    'slope_left':  [4],     # hip
                    'slope_right': [5],     # hip
                }
            else:
                # Ridge along Z
                # Left slope   (plan-x=0): trapezoid v0–v3–v5–v4
                # Right slope  (plan-x=x): trapezoid v1–v4–v5–v2
                # Front hip    (plan-z=0): triangle  v0–v4–v1
                # Back hip     (plan-z=z): triangle  v3–v2–v5
                indices = [
                    (0, 3, 5), (0, 5, 4),   # left  slope
                    (1, 4, 5), (1, 5, 2),   # right slope
                    (0, 4, 1),              # front hip
                    (3, 2, 5),              # back  hip
                ]
                face_groups = {
                    'slope_left':  [0, 1],
                    'slope_right': [2, 3],
                    'slope_front': [4],     # hip
                    'slope_back':  [5],     # hip
                }

        return vertices, indices, face_groups, {}


__all__ = [
    'Generate3DMixin',
    'RectangularGeometry3D',
    'CircularGeometry3D',
    'GableRoofGeometry3D',
    'HippedRoofGeometry3D',
    'SingleSlopeRoofGeometry3D',
    'HippedRoofOctantGeometry3D',
    'HippedInternalOctantGeometry3D',
    'GreenhouseGeometry3D',
    'HalfGableEndGeometry3D',
    'is_3d_eligible',
]
