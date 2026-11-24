"""
Draw elements that do not represent any real objects, but provide info about them.

Author: Nikolay Lysenko
"""


import math

import matplotlib.axes
import numpy as np
from matplotlib.patches import Circle, Polygon

from ..element import Element
from ..vertical_levels import VertInfoAnnotations
from ...utils import renderDim


class DimensionArrow(VertInfoAnnotations, Element):
    """Dimension arrow."""

    def __init__(
            self,
            anchor_point: tuple[float, float],
            length: float,
            orientation_angle: float = 0,
            width: int = 0.01,
            tip_length: float = 0.1,
            font_size: int = 10,
            annotate_above: bool = False,
            color: str = 'black',
            label: str | None = None,
            id: str | None = None,
    ):
        """
        Initialize an instance.

        :param anchor_point:
            coordinates (in meters) of anchor point;
            the leftmost point is anchor point if `orientation_angle == 0`
        :param length:
            length of the wall (in meters); this value is also placed to annotation
        :param orientation_angle:
            angle (in degrees) that specifies orientation of the arrow;
            it is measured between X-axis and the arrow in positive direction (counterclockwise);
            initial arrow is rotated around anchor point to get the desired orientation
        :param width:
            width of lines (in meters before scaling)
        :param tip_length:
            length of single arrow tip (in meters before scaling)
        :param font_size:
            font size
        :param annotate_above:
            if it is set to `True`, annotation is placed above the arrow (prior to its rotation)
        :param color:
            color to use for drawing the arrow and its annotation
        :param label:
            optional label for the element
        :param id:
            optional explicit ID; if None, generated from class name and label
        :return:
            freshly created instance of `DimensionArrow` class
        """
        super().__init__(anchor_point=anchor_point, label=label, id=id, color=color)
        self.length = length
        self.orientation_angle = orientation_angle
        self.width = width
        self.tip_length = tip_length
        self.font_size = font_size
        self.annotate_above = annotate_above

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw dimension arrow."""
        tip_angle = math.radians(30)
        initial_vertices = np.array([
            [0, 0],
            [
                self.tip_length - math.sin(tip_angle) * self.width,
                math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
            ],
            [
                self.tip_length,
                math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
                - math.cos(tip_angle) * self.width
            ],
            [
                self.width / 2 / math.tan(tip_angle) + self.width / math.sin(tip_angle),
                self.width / 2
            ],
            [
                self.length
                - self.width / 2 / math.tan(tip_angle) - self.width / math.sin(tip_angle),
                self.width / 2
            ],
            [
                self.length - self.tip_length,
                math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
                - math.cos(tip_angle) * self.width
            ],
            [
                self.length - self.tip_length + math.sin(tip_angle) * self.width,
                math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
            ],
            [self.length, 0],
            [
                self.length - self.tip_length + math.sin(tip_angle) * self.width,
                -math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
            ],
            [
                self.length - self.tip_length,
                -math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
                + math.cos(tip_angle) * self.width
            ],
            [
                self.length
                - self.width / 2 / math.tan(tip_angle) - self.width / math.sin(tip_angle),
                -self.width / 2
            ],
            [
                self.width / 2 / math.tan(tip_angle) + self.width / math.sin(tip_angle),
                -self.width / 2
            ],
            [
                self.tip_length,
                -math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
                + math.cos(tip_angle) * self.width
            ],
            [
                self.tip_length - math.sin(tip_angle) * self.width,
                -math.tan(tip_angle) * (self.tip_length - math.sin(tip_angle) * self.width)
            ],
        ])
        rotation_angle = math.radians(self.orientation_angle)
        rotation_matrix = np.array([
            [math.cos(rotation_angle), -math.sin(rotation_angle)],
            [math.sin(rotation_angle), math.cos(rotation_angle)],
        ])
        rotated_vertices = np.dot(rotation_matrix, initial_vertices.T).T
        shift_vector = np.array([[self.anchor_point[0], self.anchor_point[1]]])
        vertices = rotated_vertices + shift_vector
        arrow = Polygon(vertices, facecolor=self.color)
        arrow.set_zorder(self.get_zorder())
        ax.add_patch(arrow)

        initial_text_center = [
            self.length / 2,
            (self.font_size * 0.0125 if self.annotate_above else -self.font_size * 0.0125)
        ]

        text_elevation = (self.font_size * 0.0125 if self.annotate_above else -self.font_size * 0.0125)

        text = str(round(self.length,3))
        renderDim(ax,
                self.anchor_point,
                text,
                self.length,
                self.orientation_angle,
                self.font_size,
                text_elevation,
                self.color)



class PointingArrow(VertInfoAnnotations, Element):
    """
    Arrow pointing at a spot of the floor plan, with a text description.

    A single-tipped arrow points at `anchor_point`; at its far end (the break
    point) it continues as a description line at `description_line_angle`,
    with `text` centered on top of that line.
    """

    def __init__(
            self,
            anchor_point: tuple[float, float],
            length: float,
            text: str,
            orientation_angle: float = 0,
            description_line_angle: float = 0,
            descr_length: float | None = None,
            width: float = 0.01,
            tip_length: float = 0.1,
            font_size: int = 10,
            color: str = 'black',
            label: str | None = None,
            id: str | None = None,
    ):
        """
        Initialize an instance.

        :param anchor_point:
            coordinates (in meters) of the pointed spot; the arrow tip is placed there
        :param length:
            length (in meters) of the arrow from its tip to the break point;
            a negative length points the arrow the opposite way
        :param text:
            description placed on top of the description line, centered on it
        :param orientation_angle:
            angle (in degrees) between X-axis and the direction from the tip to the break point,
            counterclockwise
        :param description_line_angle:
            angle (in degrees) between X-axis and the description line, counterclockwise,
            measured from the break point; 0 = horizontal, going right
        :param descr_length:
            length (in meters) of the description line;
            default: `min(0.5, |length| / 4)`
        :param width:
            width of lines (in meters before scaling)
        :param tip_length:
            length of the arrow tip (in meters before scaling)
        :param font_size:
            font size
        :param color:
            color to use for drawing the arrow and its text
        :param label:
            optional label for the element
        :param id:
            optional explicit ID; if None, generated from class name and label
        """
        super().__init__(anchor_point=anchor_point, label=label, id=id, color=color)
        self.length = length
        self.text = str(text)
        self.orientation_angle = orientation_angle
        self.description_line_angle = description_line_angle
        self.descr_length = min(0.5, abs(length) / 4) if descr_length is None else descr_length
        self.width = width
        self.tip_length = tip_length
        self.font_size = font_size

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw pointing arrow, its description line and text."""
        length = abs(self.length)
        angle = self.orientation_angle + (180 if self.length < 0 else 0)
        w = self.width
        tip_angle = math.radians(30)
        tip_outer_x = self.tip_length - math.sin(tip_angle) * w
        tip_outer_y = math.tan(tip_angle) * tip_outer_x
        tip_inner_y = tip_outer_y - math.cos(tip_angle) * w
        shaft_start = w / 2 / math.tan(tip_angle) + w / math.sin(tip_angle)
        initial_vertices = np.array([
            [0, 0],
            [tip_outer_x, tip_outer_y],
            [self.tip_length, tip_inner_y],
            [shaft_start, w / 2],
            [length, w / 2],
            [length, -w / 2],
            [shaft_start, -w / 2],
            [self.tip_length, -tip_inner_y],
            [tip_outer_x, -tip_outer_y],
        ])
        rotation_angle = math.radians(angle)
        rotation_matrix = np.array([
            [math.cos(rotation_angle), -math.sin(rotation_angle)],
            [math.sin(rotation_angle), math.cos(rotation_angle)],
        ])
        anchor = np.array(self.anchor_point, dtype=float)
        vertices = np.dot(rotation_matrix, initial_vertices.T).T + anchor
        zorder = self.get_zorder()
        arrow = Polygon(vertices, facecolor=self.color)
        arrow.set_zorder(zorder)
        ax.add_patch(arrow)

        # Description line from the break point; a round joint (disc of the line
        # width) keeps it connected with the arrow line at any angle
        break_point = anchor + length * np.array([math.cos(rotation_angle), math.sin(rotation_angle)])
        line_angle = math.radians(self.description_line_angle)
        line_direction = np.array([math.cos(line_angle), math.sin(line_angle)])
        line_normal = np.array([-line_direction[1], line_direction[0]])
        line_end = break_point + self.descr_length * line_direction
        description_line = Polygon(
            [
                break_point + line_normal * w / 2,
                line_end + line_normal * w / 2,
                line_end - line_normal * w / 2,
                break_point - line_normal * w / 2,
            ],
            facecolor=self.color,
            snap=False,  # a sub-pixel axis-aligned rectangle would be snapped to nothing
        )
        description_line.set_zorder(zorder)
        ax.add_patch(description_line)
        joint = Circle(break_point, w / 2, facecolor=self.color, edgecolor='none')
        joint.set_zorder(zorder)
        ax.add_patch(joint)

        # Text centered on the line and rotated with it; the rotation is kept within
        # (-90, 90] so the text is never upside down and stays on the line's upper side
        text_angle = self.description_line_angle % 360
        if 90 < text_angle <= 270:
            text_angle -= 180
        text_angle_rad = math.radians(text_angle)
        text_normal = np.array([-math.sin(text_angle_rad), math.cos(text_angle_rad)])
        text_anchor = (break_point + line_end) / 2 + text_normal * (0.02 + w / 2)
        ax.text(
            text_anchor[0], text_anchor[1], self.text,
            rotation=text_angle, rotation_mode='anchor',
            horizontalalignment='center', verticalalignment='bottom',
            color=self.color, fontsize=self.font_size, zorder=zorder,
        )


class TextBox(VertInfoAnnotations, Element):
    """Text box."""

    def __init__(
            self,
            anchor_point: tuple[float, float],
            lines: list[str],
            font_size: int = 10,
            color: str = 'black',
            transparency: float = 0.75,
            edgecolor: str = 'black',
            label: str | None = None,
            id: str | None = None,
    ):
        """
        Initialize an instance.

        :param anchor_point:
            coordinates (in meters) of anchor point; the center of a text box is its anchor point
        :param lines:
            text lines to be printed
        :param font_size:
            font size
        :param color:
            color to use for drawing the text and the bounding box
        :param transparency:
            transparency of the bounding box
        :param label:
            optional label for the element
        :param id:
            optional explicit ID; if None, generated from class name and label
        """
        super().__init__(label=label, id=id, anchor_point=anchor_point, color=color)
        self.lines = lines
        self.font_size = font_size
        self.transparency = transparency
        self.edgecolor = edgecolor

    def draw(self, ax: matplotlib.axes.Axes) -> None:
        """Draw text box."""
        ax.text(
            self.anchor_point[0],
            self.anchor_point[1],
            '\n'.join(self.lines),
            verticalalignment='center',
            horizontalalignment='center',
            color = self.color,
            fontsize = self.font_size,
            bbox={'boxstyle': 'round', 'facecolor': 'white', 'alpha': self.transparency, 'edgecolor': self.edgecolor}
        )
