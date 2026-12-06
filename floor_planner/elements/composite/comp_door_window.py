"""
Composite elements combining multiple ModelElements into a single logical unit

Author: Krzysztof Bartczak
"""
from ..element import ElementBase
from ..external.window_door import WindowDoor
from ..landscaping.hardscape import FenceGate
from ...options import generate_element_id
from ...utils import rotate_point
import matplotlib.axes
import math


class Composite_WindowDoorDouble(ElementBase):
    """
    Two ``WindowDoor`` wings side by side, each half of ``doorway_width`` /
    ``door_width``: the left one hinged on the left, the right one on the right.

    Subclasses set ``_leaf`` to build the same double door from another door model.
    ``animation_gain`` (default 1) is passed to both wings (see Door).
    """
    default_layer = 'construction'
    _leaf = WindowDoor

    def __init__(
            self,
            anchor_point: tuple[float, float],
            doorway_width: float,
            door_width: float,
            thickness: float,
            orientation_angle: float = 0,
            to_the_right: bool = False,
            color: str = 'black',
            hinges_point: float = 0.95,
            opening_outside: bool = False,
            label: str | None = None,
            id: str | None = None,
            v_anchor: float | None = None,
            models_dir: str | None = None,
            textures: dict | None = None,
            animation_gain: float = 1.0,
    ):
        super().__init__()

        middle_bar_spacing = 0.00  # Space between the two wings in the 3D model (metres)
        calc_door_width = door_width/2
        calc_doorway_width = (doorway_width - middle_bar_spacing)/2

        rotated_anchor_l = rotate_point( anchor_point, 0,0, math.radians(orientation_angle))
        rotated_anchor_r = rotate_point(rotated_anchor_l, calc_doorway_width + middle_bar_spacing, 0, math.radians(orientation_angle))
        
  
        self.addToList(
            self._leaf(
                anchor_point=rotated_anchor_l,
                doorway_width=calc_doorway_width,
                door_width=calc_door_width,
                thickness=thickness,
                orientation_angle=orientation_angle,
                to_the_right=False,
                color=color,
                hinges_point=hinges_point,
                opening_outside=opening_outside,
                door_orientation_in_doorway = 1,
                door_type='hinged',
                label=label,
                v_anchor=v_anchor,
                models_dir=models_dir,
                textures=textures,
                animation_gain=animation_gain)
        )
        if True:  
            self.addToList(
                self._leaf(
                    anchor_point=rotated_anchor_r,
                    doorway_width=calc_doorway_width,
                    door_width=calc_door_width,
                    thickness=thickness,
                    orientation_angle=orientation_angle,
                    to_the_right=True,
                    color=color,
                    hinges_point=hinges_point,
                    opening_outside=opening_outside,
                    door_orientation_in_doorway = 0,
                    door_type='hinged',
                    label=label,
                    v_anchor=v_anchor,
                    models_dir=models_dir,
                    textures=textures,
                    animation_gain=animation_gain)
            )
        # Generate unique ID based on class name and label, or use provided ID
        self.id = id if id else generate_element_id(self.__class__.__name__, label)
 
    
    def draw(self, ax: matplotlib.axes.Axes) -> None:
        for element in self.getList():
            element.draw(ax)
    
    def get_id(self) -> str:
        """Get the element ID."""
        return self.id


class Composite_FenceGateDouble(Composite_WindowDoorDouble):
    """
    Double garden gate: two ``FenceGate`` leaves side by side, like
    ``Composite_WindowDoorDouble`` (same parameters).  On the default layer,
    like ``fence`` and ``fence_gate``.

    YAML type: ``composite_fence_gate_double``.
    """
    default_layer = FenceGate.default_layer
    _leaf = FenceGate
