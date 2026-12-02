"""Roof areas: footprint / slope area and pitch of roofs (docs/features/roof-areas.md)."""

import math

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pytest

from floor_planner.elements import (GableRoof, HalfGableEnd, HippedInternalOctantLeft, HippedInternalOctantRight,
                                    HippedRoof, HippedRoofOctantLeft, HippedRoofOctantRight, RoofBase, SingleSlopeRoof)
from floor_planner.floor_plan import FloorPlan
from floor_planner.options import set_element_options


@pytest.fixture(autouse=True)
def _no_options():
    set_element_options({})
    yield
    set_element_options({})


# ── Numbers ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('roof, footprint, slope, angle', [
    (GableRoof((0, 0), (10, 6), height=3.0), 60.00, 84.85, 45.0),
    (GableRoof((0, 0), (10, 6), height=3.0, extension_a=1), 70.00, 98.99, 45.0),
    (GableRoof((0, 0), (10, 6), height=3.0, orientation_angle=37), 60.00, 84.85, 45.0),
    (GableRoof((0, 0), (6, 10), height=3.0), 60.00, 84.85, 45.0),                     # ridge along Z
    (SingleSlopeRoof((0, 0), (8, 6), height=2.5), 48.00, 52.00, 22.6),
    (SingleSlopeRoof((0, 0), (8, 6), height=2.5, extension=0.5), 52.00, 56.33, 22.6),
    (HippedRoof((0, 0), (10, 10), height=3.5), 100.00, 122.07, 35.0),
    (HippedRoof((0, 0), (10, 8), height=3.5), 80.00, 106.30, 41.2),
    (HippedRoofOctantRight((0, 0), (2.5, 2.5), height=1.75), 3.125, 3.81, 35.0),
    (HippedRoofOctantLeft((0, 0), (2.5, 2.5), height=1.75, extension=0.5), 4.50, 5.49, 35.0),
    (HippedInternalOctantLeft((0, 0), (2.5, 2.5), height=1.75), 3.125, 3.81, 35.0),
    (GableRoof((0, 0), (10, 6), height=0), 60.00, 60.00, 0.0),                        # flat
])
def test_areas_against_hand_formulas(roof, footprint, slope, angle):
    areas = roof.roof_areas()
    assert areas.footprint == pytest.approx(footprint, abs=0.005)
    assert areas.slope == pytest.approx(slope, abs=0.005)
    assert areas.angles == (angle,)
    assert areas.angles_text() == f"{angle:.1f}°"
    assert areas.footprint_by_angle() == {angle: pytest.approx(footprint, abs=0.005)}


@pytest.mark.parametrize('roof', [
    GableRoof((1, 2), (10, 6), height=3.0, extension_a=1, extension_b=0.4, orientation_angle=120),
    SingleSlopeRoof((1, 2), (8, 6), height=2.5, extension=0.5, orientation_angle=45),
    HippedRoof((1, 2), (10, 8), height=3.5, orientation_angle=10),
    HippedRoofOctantRight((1, 2), (2.5, 3), height=1.75, extension=0.5, orientation_angle=270),
    HippedInternalOctantLeft((1, 2), (2.5, 3), height=1.75, extension=0.5, orientation_angle=90),
])
def test_footprint_is_slope_times_cos_angle_per_face(roof):
    areas = roof.roof_areas()
    for name, (slope, footprint, angle) in areas.faces.items():
        assert footprint == pytest.approx(slope * math.cos(math.radians(angle)), abs=0.01), name
    assert areas.slope == pytest.approx(sum(f[0] for f in areas.faces.values()))
    assert areas.footprint == pytest.approx(sum(f[1] for f in areas.faces.values()))
    # thickness and underside do not change the outer surface
    assert roof.roof_areas() is roof.roof_areas()


def test_thickness_and_inner_height_do_not_matter():
    plain = GableRoof((0, 0), (10, 6), height=3.0).roof_areas()
    other = GableRoof((0, 0), (10, 6), height=3.0, roof_thickness=0.1, inner_height=0).roof_areas()
    assert (other.slope, other.footprint, other.angles) == (plain.slope, plain.footprint, plain.angles)


def test_purpose_and_roof_base():
    assert GableRoof((0, 0), (10, 6)).purpose is None
    for roof in (GableRoof((0, 0), (10, 6), purpose='main'), HippedRoof((0, 0), (10, 6), purpose='main'),
                 SingleSlopeRoof((0, 0), (8, 6), purpose='main'), HippedRoofOctantLeft((0, 0), (2, 2), purpose='main'),
                 HippedInternalOctantLeft((0, 0), (2, 2), purpose='main')):
        assert roof.purpose == 'main' and isinstance(roof, RoofBase)
    assert not isinstance(HalfGableEnd((0, 0), 2, 0.2), RoofBase)
    with pytest.raises(TypeError):
        HalfGableEnd((0, 0), 2, 0.2, purpose='main')


# ── Drawing ───────────────────────────────────────────────────────────────────

def _texts(*roofs):
    _, ax = plt.subplots()
    for roof in roofs:
        roof.draw(ax)
    texts = [(t.get_text(), t) for t in ax.texts]
    plt.close()
    return texts


def test_area_text_off_by_default():
    assert _texts(GableRoof((0, 0), (10, 6), height=3.0, label='A')) == []


def test_area_text_style_and_placement():
    set_element_options({'Roof': {'area': True, 'label_color': 'black'}})
    labeled = GableRoof((0, 0), (10, 6), height=3.0, label='North')
    (label, _), (area, artist) = _texts(labeled)
    assert label == 'North' and area == '60.0m²/84.9m²\n45.0°'
    assert artist.get_fontsize() == RoofBase.AREA_FONT_SIZE and artist.get_color() == RoofBase.AREA_COLOR
    assert artist.xy == pytest.approx((5.0, 3.0)) and artist.xyann == (0.0, -13.0)     # one line below the label
    assert artist.get_verticalalignment() == 'top' and artist.get_bbox_patch().get_alpha() == 0.75
    # No label drawn: centred on the label point
    ((area, artist),) = _texts(GableRoof((0, 0), (10, 6), height=3.0))
    assert artist.xyann == (0.0, 0.0) and artist.get_verticalalignment() == 'center'
    # Rotated: the offset follows the roof
    (_, _), (_, artist) = _texts(GableRoof((0, 0), (10, 6), height=3.0, label='R', orientation_angle=90))
    assert artist.xyann == pytest.approx((13.0, 0.0)) and artist.get_rotation() == 90


def test_area_text_without_label_color_sits_on_the_label_point():
    set_element_options({'Roof': {'area': True}})
    ((_, artist),) = _texts(GableRoof((0, 0), (10, 6), height=3.0, label='no colour, no label drawn'))
    assert artist.xyann == (0.0, 0.0)


def test_area_option_per_type_and_octant():
    set_element_options({'Roof': {'area': True}, 'GableRoof': {'area': False}})
    texts = _texts(GableRoof((0, 0), (10, 6), height=3.0), HippedRoofOctantRight((0, 0), (2.5, 2.5), height=1.75),
                   SingleSlopeRoof((0, 0), (8, 6), height=2.5))
    assert [t for t, _ in texts] == ['3.1m²/3.8m²\n35.0°', '48.0m²/52.0m²\n22.6°']


@pytest.mark.parametrize('cls, left', [(HippedRoofOctantRight, HippedRoofOctantLeft),
                                       (HippedInternalOctantRight, HippedInternalOctantLeft)])
def test_octant_text_sits_at_three_quarters_of_the_depth(cls, left):
    """Away from the apex / valley where neighbouring octants meet: 3/4 of the depth, centred in the width."""
    set_element_options({'Roof': {'area': True}})
    ((_, artist),) = _texts(cls((1, 2), (4, 8), height=3.0))
    assert artist.xy == pytest.approx((1 + 1.5, 2 + 6))
    ((_, artist),) = _texts(cls((1, 2), (4, 8), height=3.0, orientation_angle=90))
    assert artist.xy == pytest.approx((1 - 6, 2 + 1.5))
    ((_, artist),) = _texts(left((1, 2), (4, 8), height=3.0))
    assert artist.xy == pytest.approx((1 - 1.5, 2 + 6))


# ── Report ────────────────────────────────────────────────────────────────────

def _report(roofs, **params):
    floor_plan = FloorPlan((0, 0), (30, 30))
    for roof in roofs:
        floor_plan.add_element(roof)
    floor_plan.draw_report(anchor_point=(1, 20), **params)
    texts = [(t.get_text(), round(t.get_position()[0], 3)) for t in floor_plan.ax.texts]
    plt.close(floor_plan.fig)
    return texts


ROOFS = [
    GableRoof((0, 0), (10, 6), height=3.0, label='North wing', purpose='main'),
    SingleSlopeRoof((0, 7), (8, 6), height=2.5, extension=0.5, label='Porch'),
    HippedRoofOctantRight((15, 3), (2.5, 2.5), height=1.75, label='Corner NE', purpose='main'),
    HippedRoof((20, 0), (6, 6), height=3.5),                                    # unlabeled: not listed
]


def test_report_columns_rows_and_totals():
    texts = _report(ROOFS, roof_areas=True, total_area=True)
    assert [t for t, _ in texts] == [
        'main roof areas:', '  • North wing:', '60.00m²/84.85m² 45.0°', '  • Corner NE:', '3.12m²/3.81m² 35.0°',
        'Total slope area: 88.67 m²', 'Footprint at 35.0°: 3.12 m²', 'Footprint at 45.0°: 60.00 m²',
        'Other roof areas:', '  • Porch:', '52.00m²/56.33m² 22.6°',
        'Total slope area: 56.33 m²', 'Footprint at 22.6°: 52.00 m²',
    ]
    # Roof columns are 1.5 a room column (fontsize / 4 * * (1/160*self.scale) ) wide 
    xs = {t: x for t, x in texts}
    assert xs['main roof areas:'] == 1 and xs['Other roof areas:'] == 11.312
    assert xs['60.00m²/84.85m² 45.0°'] == pytest.approx(10.281)


def test_report_without_totals_and_without_roofs():
    texts = [t for t, _ in _report(ROOFS, roof_areas=True)]
    assert texts == ['main roof areas:', '  • North wing:', '60.00m²/84.85m² 45.0°', '  • Corner NE:',
                     '3.12m²/3.81m² 35.0°', 'Other roof areas:', '  • Porch:', '52.00m²/56.33m² 22.6°']
    assert _report(ROOFS, areas=True, total_area=True) == []
    assert _report([], roof_areas=True, total_area=True, notes=['n']) == [('n', 1)]


def test_report_angle_totals_add_up_across_roofs():
    roofs = [GableRoof((0, 0), (10, 6), height=3.0, label='A'), GableRoof((0, 0), (4, 4), height=2.0, label='B'),
             SingleSlopeRoof((0, 0), (8, 6), height=2.5, label='C')]
    texts = [t for t, _ in _report(roofs, roof_areas=True, total_area=True)]
    assert texts[-3:] == ['Total slope area: 159.48 m²', 'Footprint at 22.6°: 48.00 m²', 'Footprint at 45.0°: 76.00 m²']
