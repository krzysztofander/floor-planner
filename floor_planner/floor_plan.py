"""
Draw single floor plan.

Author: Nikolay Lysenko
"""


from pathlib import Path
from typing import Optional
from collections import defaultdict

import matplotlib.pyplot as plt
import numpy as np

from .constants import METERS_PER_INCH
from .elements import ElementBase, Room, RoofBase
from .layers import FloorPlanLayers, apply_layer

class FloorPlan:
    """Floor plan."""

    def __init__(
            self,
            bottom_left_corner: tuple[float, float],
            top_right_corner: tuple[float, float],
            scale_numerator: int = 1,
            scale_denominator: int = 100,
            grid_major_step: Optional[float] = None,
            grid_minor_step: Optional[float] = None,
    ):
        """
        Initialize an instance.

        :param bottom_left_corner:
            coordinates (in meters before scaling) of the bottom left corner of the floor plan
        :param top_right_corner:
            coordinates (in meters before scaling) of the top right corner of the floor plan
        :param scale_numerator:
            scale numerator
        :param scale_denominator:
            scale denominator
        :param grid_major_step:
            step (in meters before scaling) between major grid lines
        :param grid_minor_step:
            step (in meters before scaling) between minor grid lines
        :return:
            freshly created instance of `FloorPlan` class
        """
        horizontal_len = top_right_corner[0] - bottom_left_corner[0]
        vertical_len = top_right_corner[1] - bottom_left_corner[1]
        scale = scale_numerator / scale_denominator
        self.scale = scale
        fig_width = horizontal_len * scale / METERS_PER_INCH
        fig_height = vertical_len * scale / METERS_PER_INCH

        fig = plt.figure(figsize=(fig_width, fig_height))
        ax = fig.add_subplot(111)
        # Adjust margins (values are fractions of figure width/height, 0-1)
        fig.subplots_adjust(left=0.025, right=0.975, bottom=0.025, top=0.975)
        ax.set_aspect('equal')
        ax.tick_params(
            which='both',
            left=False, right=False, bottom=False, top=False,
            labelleft=False, labelright=False, labelbottom=False, labeltop=False,
        )
        ax.spines['left'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['bottom'].set_visible(False)
        ax.spines['top'].set_visible(False)

        if grid_major_step is not None:
            major_xticks = np.arange(
                bottom_left_corner[0],
                top_right_corner[0] + 0.5 * grid_major_step,
                grid_major_step
            )
            major_yticks = np.arange(
                bottom_left_corner[1],
                top_right_corner[1] + 0.5 * grid_major_step,
                grid_major_step
            )
            ax.set_xticks(major_xticks)
            ax.set_yticks(major_yticks)
            ax.grid(which='major', color='orange', alpha=0.25)
        if grid_minor_step is not None:
            minor_xticks = np.arange(
                bottom_left_corner[0],
                top_right_corner[0] + 0.5 * grid_minor_step,
                grid_minor_step
            )
            minor_yticks = np.arange(
                bottom_left_corner[1],
                top_right_corner[1] + 0.5 * grid_minor_step,
                grid_minor_step
            )
            ax.set_xticks(minor_xticks, minor=True)
            ax.set_yticks(minor_yticks, minor=True)
            ax.grid(which='minor', color='orange', alpha=0.1)

        ax.set_xlim(bottom_left_corner[0], top_right_corner[0])
        ax.set_ylim(bottom_left_corner[1], top_right_corner[1])

        self.fig = fig
        self.ax = ax
        self.title = None
        self.elements: list[ElementBase] = []
        self.v_anchor: float = 0.0  # Y-axis elevation for 3D export (set from YAML)
        # Layers to draw (2D) and export (3D), see floor_planner.layers; default = everything
        self.layers = FloorPlanLayers()
        # False = no 3D export of this floor plan (set from YAML)
        self.export_3d: bool = True

    def add_title(
            self, text: str, font_size: int, rel_x: float = 0.5, rel_y: float = 0.95, **kwargs
    ) -> None:
        """
        Add title to the floor plan.

        :param text:
            title text
        :param font_size:
            font size
        :param rel_x:
            relative horizontal position of the text center;
            a float between 0 and 1;
            value of 0 corresponds to the left edge and value of 1 corresponds to the right edge
        :param rel_y:
            relative vertical position of the text center;
            a float between 0 and 1;
            value of 0 corresponds to the bottom edge and value of 1 corresponds to the top edge
        :return:
            None
        """
        self.fig.text(
            rel_x, rel_y, text,
            horizontalalignment='center', transform=self.fig.transFigure, size=font_size, **kwargs
        )
        self.title = text

    def add_element(self, element: ElementBase) -> None:
        """
        Add element.

        :param element:
            element to be added
        :return:
            None
        """
        self.elements.append(element)

    def draw_elements(self) -> None:
        """
        Draw elements added by add_element method.

        :param elements:
            None
        :return:
            None
        """
        print (f"Drawing floor plan {self.title} elements...")

        layers_2d = self.layers.layers_2d
        self._print_excluded_layers(layers_2d)
        if layers_2d is None:
            for element in self.elements:
                element.draw(self.ax)
            return

        for element in self.get_drawn_elements():
            before = set(self.ax.get_children())
            element.draw(self.ax)
            drawn = [artist for artist in self.ax.get_children() if artist not in before]
            spec = None if self._is_container(element) else layers_2d[element.get_layer()]
            apply_layer(drawn, spec)

    @staticmethod
    def _is_container(element: ElementBase) -> bool:
        """Group and Room do not belong to a layer."""
        return getattr(element, 'IS_CONTAINER', False)

    def _elements_on(self, layer_names) -> list[ElementBase]:
        """All elements if ``layer_names`` is None, else containers and the elements on those layers."""
        if layer_names is None:
            return list(self.elements)
        return [element for element in self.elements
                if self._is_container(element) or element.get_layer() in layer_names]

    def excluded_layers(self, layer_names) -> list[str]:
        """
        Layers that elements of this floor plan are on but that ``layer_names`` does not list.

        :param layer_names:
            the layers drawn (``layers.2d``) or exported (``layers.3d``); None = no filtering
        :return:
            sorted layer names; empty if nothing is filtered out
        """
        if layer_names is None:
            return []
        used = {element.get_layer() for element in self.elements if not self._is_container(element)}
        return sorted(used - set(layer_names))

    def _print_excluded_layers(self, layer_names) -> None:
        """Tell which layers of this floor plan are left out of the 2D drawing / 3D export."""
        for name in self.excluded_layers(layer_names):
            print(f"    Elements of layer '{name}' not included")

    def get_drawn_elements(self) -> list[ElementBase]:
        """Elements drawn in 2D (``layers.2d``)."""
        return self._elements_on(self.layers.layers_2d)

    def get_exported_elements(self) -> list[ElementBase]:
        """Elements exported to 3D (``layers.3d``); only they cut openings in the exported walls."""
        return self._elements_on(self.layers.layers_3d)

    def draw_report(
            self,
            anchor_point: tuple[float, float],
            areas: bool = False,
            total_area: bool = False,
            notes: list[str] = None,
            fontsize: int = 11,
            roof_areas: bool = False,
    ) -> None:
        """
        Draw a report at the specified location on the floor plan.

        One column per ``purpose`` group of the labeled rooms, then one per
        ``purpose`` group of the labeled roofs (see docs/features/roof-areas.md).

        :param anchor_point:
            (x, y) coordinates where report should be drawn
        :param areas:
            if True, list all labeled rooms with their inner areas
        :param total_area:
            if True, display the totals: the sum of the room areas per column,
            and for roofs the total slope area and the footprint per pitch
        :param notes:
            optional list of note strings to display at the top of report
        :param fontsize:
            font size for the report text
        :param roof_areas:
            if True, list all labeled roofs: footprint / slope area and pitch
        :return:
            None
        """
        x, y = anchor_point
        line_height = 0.3 * fontsize /11 # Spacing between lines
        row_width = fontsize/(160 * self.scale) # gives good results
        current_y = y
        font_size = fontsize

        # Draw notes first
        if notes:
            for note in notes:
                self.ax.text(
                    x, current_y, note,
                    fontsize=font_size,
                    verticalalignment='top',
                    horizontalalignment='left',
                    style='italic'
                )
                current_y -= line_height

            # Add extra spacing after notes
            current_y -= line_height * 0.5
        columns_y = current_y

        # Grouped iteration over labeled rooms, the grouping element is room's purpose
        # (lists keep the declaration order, so the output is the same in every run)
        rooms_by_purpose = defaultdict(list)
        for room in self.elements:
            if isinstance(room, Room) and room.label:
                rooms_by_purpose[room.purpose].append(room)
        for purpose, rooms in rooms_by_purpose.items():
            rows = [(f"  • {room.label}:", f"{room.inner_area:.2f}m²") for room in rooms] if areas else []
            totals = [f"Total Area: {sum(room.inner_area for room in rooms):.2f} m²"] if total_area else []
            self._draw_area_column(x, columns_y, f"{purpose if purpose is not None else 'Other'} room areas:",
                                   rows, totals, font_size, line_height, row_width)
            x += row_width

        if roof_areas:
            # Roof rows are wider ("<footprint>m²/<slope>m² <pitch>°"): 1.5 the room column
            roof_row_width = 1.5 * row_width
            roofs_by_purpose = defaultdict(list)
            for roof in self.elements:
                if isinstance(roof, RoofBase) and roof.label:
                    roofs_by_purpose[roof.purpose].append(roof)
            for purpose, roofs in roofs_by_purpose.items():
                rows = []
                slope_total = 0.0
                footprint_by_angle: dict[float, float] = defaultdict(float)
                for roof in roofs:
                    roof_area = roof.roof_areas()
                    rows.append((f"  • {roof.label}:",
                                 f"{roof_area.footprint:.2f}m²/{roof_area.slope:.2f}m² {roof_area.angles_text()}"))
                    slope_total += roof_area.slope
                    for angle, footprint in roof_area.footprint_by_angle().items():
                        footprint_by_angle[angle] += footprint
                totals = []
                if total_area:
                    totals.append(f"Total slope area: {slope_total:.2f} m²")
                    totals += [f"Footprint at {angle:.1f}°: {footprint:.2f} m²"
                               for angle, footprint in sorted(footprint_by_angle.items())]
                self._draw_area_column(x, columns_y, f"{purpose if purpose is not None else 'Other'} roof areas:",
                                       rows, totals, font_size, line_height, roof_row_width)
                x += roof_row_width

    def _draw_area_column(self, x: float, y: float, title: str, rows: list[tuple[str, str]], totals: list[str],
                          font_size: int, line_height: float, row_width: float) -> None:
        """
        One column of the report: a bold ``title`` over ``rows`` (text at the
        left, value right-aligned at ``row_width``), then the bold ``totals``.
        Nothing is drawn for an empty ``rows``; ``totals`` are drawn anyway.
        """
        current_y = y
        if rows:
            self.ax.text(
                x, current_y, title,
                fontsize=font_size + 1,
                verticalalignment='top',
                horizontalalignment='left',
                weight='bold'
            )
            current_y -= line_height
            for left, right in rows:
                self.ax.text(
                    x, current_y, left,
                    fontsize=font_size,
                    verticalalignment='top',
                    horizontalalignment='left'
                )
                self.ax.text(
                    x + row_width*0.9, current_y, right,
                    fontsize=font_size,
                    verticalalignment='top',
                    horizontalalignment='right'
                )
                current_y -= line_height
            # Add spacing before total
            current_y -= line_height * 0.3
        for total in totals:
            self.ax.text(
                x, current_y, total,
                fontsize=font_size + 1,
                verticalalignment='top',
                horizontalalignment='left',
                weight='bold'
            )
            current_y -= line_height

    def export_to_gltf(
            self,
            output_dir: str | Path,
            filename: str = "floor_plan_3d.gltf",
            v_anchor: float | None = None,
            yaml_dirs: list[Path] | None = None,
    ) -> Path:
        """
        Export floor plan to glTF 2.0 format for 3D visualization.
        
        Creates a glTF file with:
        - External model references (from models/ directory)
        - Transform hierarchy (placement × normalization)
        - Materials and textures
        
        Args:
            output_dir: Directory to write glTF files and textures
            filename: Output filename (default: floor_plan_3d.gltf)
            yaml_dirs: Folders of the project's YAML files; textures named in
                       YAML are searched relative to them first
        
        Returns:
            Path to exported glTF file
        
        Example:
            >>> floor_plan.export_to_gltf("output/3d", "my_floor_plan.gltf")
        """
        from floor_planner.gltf_exporter import export_floor_plan_to_gltf
        
        output_path = export_floor_plan_to_gltf(
            elements=self.get_exported_elements(),
            output_dir=Path(output_dir),
            filename=filename,
            v_anchor=self.v_anchor if v_anchor is None else v_anchor,
            yaml_dirs=yaml_dirs
        )
        
        print(f"Exported glTF file: {output_path}")
        self._print_excluded_layers(self.layers.layers_3d)
        return output_path
