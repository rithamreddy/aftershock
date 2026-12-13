"""Floor-plan parser, matcher and typology (spec 4.5).

The expected wall values were worked out by hand from the raw polygon coordinates in each
model.svg (CubiCasa5K draws walls as mitred trapezoids: centreline length = mean of the two long
edges, thickness = distance between them) at the plans' 1 cm per pixel. See docs/validation.md.
"""

import pytest

from aftershock_pipeline import CUBICASA_DIR
from aftershock_pipeline.sources import floorplans as fp

# plan id -> [(wall index in document order, length m, thickness m, openings m)]
HAND = {
    "1245": [(0, (837.91 + 892.91) / 2 / 100, 0.34, None), (1, (1037.24 + 973.24) / 2 / 100, 0.22, 0.0)],
    "1318": [(0, (844.76 + 780.73) / 2 / 100, 0.33, None), (1, (1049.01 + 999.66) / 2 / 100, 0.3203, None)],
    "3858": [(0, (815.24 + 861.24) / 2 / 100, 0.23, (83.97 + 256.05 + 224.86) / 100),
             (1, (459.97 + 482.97) / 2 / 100, 0.23, 0.0)],
}


@pytest.fixture(scope="module")
def plans():
    return {pid: fp.parse_svg(CUBICASA_DIR / pid / "model.svg", pid) for pid in HAND}


@pytest.mark.parametrize("pid", sorted(HAND))
def test_scale_from_dimension_labels_is_one_cm_per_pixel(plans, pid):
    assert plans[pid].scale_m_per_px == pytest.approx(0.01, rel=0.02)
    assert plans[pid].scale_samples >= 8


@pytest.mark.parametrize("pid", sorted(HAND))
def test_hand_checked_walls_within_2_percent(plans, pid):
    for index, length, thickness, openings in HAND[pid]:
        wall = plans[pid].walls[index]
        assert wall.external
        assert wall.length == pytest.approx(length, rel=0.02)
        assert wall.thickness_m == pytest.approx(thickness, rel=0.02)
        if openings is not None:
            assert wall.openings_m == pytest.approx(openings, rel=0.02)


def test_imperial_labels_parse():
    assert fp._IMPERIAL.search("5'7\" x 2'1\"").groups() == ("5", "7", "2", "1")


def test_wall_stats_split_by_direction_and_net_of_openings():
    walls = [fp.Wall(0, 0, 10, 0, 0.2, True, openings_m=4), fp.Wall(0, 0, 0, 5, 0.1)]
    s = fp.wall_stats(walls, 50.0, None)
    assert s["wall_length_x_m"] == pytest.approx(6) and s["gross_wall_length_x_m"] == pytest.approx(10)
    assert s["wall_length_y_m"] == pytest.approx(5)
    assert s["wall_density_x"] == pytest.approx(6 * 0.2 / 50)
    assert s["wall_density_y"] == pytest.approx(5 * 0.1 / 50)


def test_garage_typology_front_is_80_percent_open():
    walls = fp.garage_ground_floor(10.0, 20.0, 0.3, 0.12)
    front = [w for w in walls if w.y1 == w.y2 == -10.0]
    assert sum(w.length for w in front) == pytest.approx(10.0 * (1 - fp.GARAGE_FRONT_OPENING_RATIO))
    back = [w for w in walls if w.y1 == w.y2 == 10.0]
    assert sum(w.length for w in back) == pytest.approx(10.0)
    sides = [w for w in walls if w.x1 == w.x2 and abs(w.x1) == 5.0]
    assert len(sides) == 2 and all(w.length == pytest.approx(20.0) for w in sides)


def test_matcher_prefers_area_and_aspect(plans):
    pool = list(plans.values())
    best, _ = fp.match_plan(pool, plans["3858"].area_m2, plans["3858"].width_m, plans["3858"].depth_m)
    assert best.plan_id == "3858"


def test_place_plan_fits_inside_the_footprint_rectangle(plans):
    placed, scale, _ = fp.place_plan(plans["1245"], 6.0, 15.0)
    xs = [v for w in placed for v in (w.x1, w.x2)]
    ys = [v for w in placed for v in (w.y1, w.y2)]
    assert max(xs) - min(xs) <= 6.0 + 1e-9 and max(ys) - min(ys) <= 15.0 + 1e-9
    assert min(xs) >= -3.0 - 1e-9 and min(ys) >= -7.5 - 1e-9


def test_tiling_uses_every_cell(plans):
    tiled = fp.tile_floor(list(plans.values()), 45.0, 20.0, 10.0, 4)
    assert tiled["cols"] * tiled["rows"] == 4
    assert len(tiled["walls"]) == 4 * len(tiled["plan"].walls)


def test_multi_floor_files_are_rejected(tmp_path):
    svg = tmp_path / "model.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><g class="Floor"/><g class="Floor"/></svg>')
    with pytest.raises(ValueError, match="floors"):
        fp.parse_svg(svg)


def test_every_subset_plan_parses():
    svgs = sorted(CUBICASA_DIR.glob("*/model.svg"))
    assert 3 <= len(svgs) <= 40
    for svg in svgs:
        plan = fp.parse_svg(svg, svg.parent.name)
        assert 20 <= plan.area_m2 <= 250 and plan.walls
