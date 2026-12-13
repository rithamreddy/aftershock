"""One test per derivation rule (spec 4.4), plus the P-154 seismicity region."""

import pytest

from aftershock_pipeline import derive
from aftershock_pipeline.ids import BlockLot
from aftershock_pipeline.sources.records import is_seismic


def permit(status, description="Soft story retrofit per Ordinance 66-13", completed=None):
    return {"status": status, "description": description, "completed_date": completed}


class TestRule1RetrofitStatus:
    def test_program_says_work_complete(self):
        assert derive.retrofit_status("Work Complete, CFC Issued", [])[0] == "completed"

    def test_completed_seismic_permit(self):
        assert derive.retrofit_status("Non-Compliant", [permit("complete")])[0] == "completed"

    def test_permit_with_completion_date_counts(self):
        assert derive.retrofit_status(None, [permit("expired", completed="2016-03-01")])[0] == "completed"

    def test_issued_permit_is_in_progress(self):
        assert derive.retrofit_status("Permit Issued", [permit("issued")])[0] == "in_progress"

    def test_nothing_found(self):
        value, rule = derive.retrofit_status(None, [])
        assert value == "none_found" and "4.4-1" in rule

    @pytest.mark.parametrize("text,expected", [
        ("SOFT STORY RETROFIT", True), ("soft-story upgrade", True), ("Seismic strengthening", True),
        ("Install shear wall at garage", True), ("New steel moment frame", True), ("FOUNDATION BOLTING", True),
        ("Kitchen remodel", False), ("Replace windows in kind", False),
    ])
    def test_seismic_pattern(self, text, expected):
        assert is_seismic({"description": text}) is expected


class TestRule2StructuralSystem:
    def test_wood_listed_is_w1a(self):
        assert derive.structural_system("D", "Residential", 3, 6, 600, True, 1923)[0] == "W1A"

    def test_wood_residential_3_stories_5_units_is_w1a(self):
        assert derive.structural_system("D", "Multi-Family Residential", 3, 5, 600, False, 1990)[0] == "W1A"

    def test_small_wood_is_w1(self):
        assert derive.structural_system("D", "Single Family Residential", 2, 1, 279.0, False, 1907)[0] == "W1"

    def test_large_wood_is_w2(self):
        assert derive.structural_system("D", "Commercial Retail", 2, 0, 280.0, False, 1950)[0] == "W2"

    def test_concrete_is_c1(self):
        assert derive.structural_system("B", "Residential", 4, 15, 1500, False, 1908)[0] == "C1"

    def test_masonry_is_urm(self):
        assert derive.structural_system("C", "Commercial", 2, 0, 500, False, 1910)[0] == "URM"

    def test_steel_is_s1(self):
        assert derive.structural_system("A", "Office", 10, 0, 9000, False, 1985)[0] == "S1"

    def test_unknown_is_null_with_rule(self):
        value, rule = derive.structural_system(None, None, None, None, None, None, None)
        assert value is None and "W1A" in rule


class TestRule3HazusType:
    @pytest.mark.parametrize("system,stories,expected", [
        ("W1A", 3, "W1"), ("W1", 2, "W1"), ("W2", 2, "W2"),
        ("C1", 3, "C1L"), ("C1", 4, "C1M"), ("C1", 7, "C1M"), ("C1", 8, "C1H"),
        ("URM", 2, "URML"), ("URM", 3, "URMM"), ("S1", 3, "S1L"), ("S1", 5, "S1M"),
    ])
    def test_mapping(self, system, stories, expected):
        assert derive.hazus_type(system, stories)[0] == expected


class TestRule4CodeLevel:
    @pytest.mark.parametrize("year,retrofit,expected", [
        (1940, "none_found", "pre"), (1941, "none_found", "moderate"), (1975, "none_found", "moderate"),
        (1976, "none_found", "high"), (1923, "completed", "moderate"), (1960, "completed", "high"),
        (2003, "completed", "high"), (1923, "in_progress", "pre"),
    ])
    def test_levels(self, year, retrofit, expected):
        assert derive.code_level(year, retrofit)[0] == expected

    def test_unknown_year(self):
        assert derive.code_level(None, None)[0] is None


class TestRule5SiteClass:
    @pytest.mark.parametrize("vs30,expected", [
        (1501, "A"), (1500, "B"), (761, "B"), (760, "C"), (361, "C"), (360, "D"), (180, "D"), (179.9, "E"),
    ])
    def test_boundaries(self, vs30, expected):
        assert derive.site_class(vs30)[0] == expected


class TestRule6Height:
    def test_footprint_height_is_documented(self):
        assert derive.height_m(12.384, 3)[:2] == (12.38, "documented")

    def test_default_is_three_metres_per_story(self):
        assert derive.height_m(None, 4)[:2] == (12.0, "default")


class TestRule7FloorArea:
    def test_square_feet_to_square_metres(self):
        assert derive.floor_area_m2(3000)[0] == pytest.approx(278.71, abs=0.01)

    def test_zero_area_is_unknown(self):
        assert derive.floor_area_m2(0)[0] is None


class TestSeismicityRegion:
    @pytest.mark.parametrize("ss,s1,expected", [
        (0.2, 0.05, "low"), (0.3, 0.05, "moderate"), (0.6, 0.1, "moderately_high"),
        (1.2, 0.3, "high"), (1.5, 0.3, "very_high"), (1.2, 0.6, "very_high"),
    ])
    def test_table_2_2(self, ss, s1, expected):
        assert derive.seismicity_region(ss, s1)[0] == expected


class TestIds:
    def test_block_lot_with_suffixes(self):
        bl = BlockLot.from_text("443A/15")
        assert str(bl) == "0443A/015" and bl.building_id == "sf-0443a-015"


'''

"""One test per derivation rule (spec 4.4), plus the P-154 seismicity region."""

import pytest

from aftershock_pipeline import derive
from aftershock_pipeline.ids import BlockLot
from aftershock_pipeline.sources.records import is_seismic


def permit(status, description="Soft story retrofit per Ordinance 66-13", completed=None):
    return {"status": status, "description": description, "completed_date": completed}


class TestRule1RetrofitStatus:
    def test_program_says_work_complete(self):
        assert derive.retrofit_status("Work Complete, CFC Issued", [])[0] == "completed"

    def test_completed_seismic_permit(self):
        assert derive.retrofit_status("Non-Compliant", [permit("complete")])[0] == "completed"

    def test_permit_with_completion_date_counts(self):
        assert derive.retrofit_status(None, [permit("expired", completed="2016-03-01")])[0] == "completed"

    def test_issued_permit_is_in_progress(self):
        assert derive.retrofit_status("Permit Issued", [permit("issued")])[0] == "in_progress"

    def test_nothing_found(self):
        value, rule = derive.retrofit_status(None, [])
        assert value == "none_found" and "4.4-1" in rule

    @pytest.mark.parametrize("text,expected", [
        ("SOFT STORY RETROFIT", True), ("soft-story upgrade", True), ("Seismic strengthening", True),
        ("Install shear wall at garage", True), ("New steel moment frame", True), ("FOUNDATION BOLTING", True),
        ("Kitchen remodel", False), ("Replace windows in kind", False),
    ])
    def test_seismic_pattern(self, text, expected):
        assert is_seismic({"description": text}) is expected


class TestRule2StructuralSystem:
    def test_wood_listed_is_w1a(self):
        assert derive.structural_system("D", "Residential", 3, 6, 600, True, 1923)[0] == "W1A"

    def test_wood_residential_3_stories_5_units_is_w1a(self):
        assert derive.structural_system("D", "Multi-Family Residential", 3, 5, 600, False, 1990)[0] == "W1A"

    def test_small_wood_is_w1(self):
        assert derive.structural_system("D", "Single Family Residential", 2, 1, 279.0, False, 1907)[0] == "W1"

    def test_large_wood_is_w2(self):
        assert derive.structural_system("D", "Commercial Retail", 2, 0, 280.0, False, 1950)[0] == "W2"

    def test_concrete_is_c1(self):
        assert derive.structural_system("B", "Residential", 4, 15, 1500, False, 1908)[0] == "C1"

    def test_masonry_is_urm(self):
        assert derive.structural_system("C", "Commercial", 2, 0, 500, False, 1910)[0] == "URM"

    def test_steel_is_s1(self):
        assert derive.structural_system("A", "Office", 10, 0, 9000, False, 1985)[0] == "S1"

    def test_unknown_is_null_with_rule(self):
        value, rule = derive.structural_system(None, None, None, None, None, None, None)
        assert value is None and "W1A" in rule


class TestRule3HazusType:
    @pytest.mark.parametrize("system,stories,expected", [
        ("W1A", 3, "W1"), ("W1", 2, "W1"), ("W2", 2, "W2"),
        ("C1", 3, "C1L"), ("C1", 4, "C1M"), ("C1", 7, "C1M"), ("C1", 8, "C1H"),
        ("URM", 2, "URML"), ("URM", 3, "URMM"), ("S1", 3, "S1L"), ("S1", 5, "S1M"),
    ])
    def test_mapping(self, system, stories, expected):
        assert derive.hazus_type(system, stories)[0] == expected


class TestRule4CodeLevel:
    @pytest.mark.parametrize("year,retrofit,expected", [
        (1940, "none_found", "pre"), (1941, "none_found", "moderate"), (1975, "none_found", "moderate"),
        (1976, "none_found", "high"), (1923, "completed", "moderate"), (1960, "completed", "high"),
        (2003, "completed", "high"), (1923, "in_progress", "pre"),
    ])
    def test_levels(self, year, retrofit, expected):
        assert derive.code_level(year, retrofit)[0] == expected

    def test_unknown_year(self):
        assert derive.code_level(None, None)[0] is None


class TestRule5SiteClass:
    @pytest.mark.parametrize("vs30,expected", [
        (1501, "A"), (1500, "B"), (761, "B"), (760, "C"), (361, "C"), (360, "D"), (180, "D"), (179.9, "E"),
    ])
    def test_boundaries(self, vs30, expected):
        assert derive.site_class(vs30)[0] == expected


class TestRule6Height:
    def test_footprint_height_is_documented(self):
        assert derive.height_m(12.384, 3)[:2] == (12.38, "documented")

    def test_default_is_three_metres_per_story(self):
        assert derive.height_m(None, 4)[:2] == (12.0, "default")


class TestRule7FloorArea:
    def test_square_feet_to_square_metres(self):
        assert derive.floor_area_m2(3000)[0] == pytest.approx(278.71, abs=0.01)

    def test_zero_area_is_unknown(self):
        assert derive.floor_area_m2(0)[0] is None


class TestSeismicityRegion:
    @pytest.mark.parametrize("ss,s1,expected", [
        (0.2, 0.05, "low"), (0.3, 0.05, "moderate"), (0.6, 0.1, "moderately_high"),
        (1.2, 0.3, "high"), (1.5, 0.3, "very_high"), (1.2, 0.6, "very_high"),
    ])
    def test_table_2_2(self, ss, s1, expected):
        assert derive.seismicity_region(ss, s1)[0] == expected


class TestIds:
    def test_block_lot_with_suffixes(self):
        bl = BlockLot.from_text("443A/15")
        assert str(bl) == "0443A/015" and bl.building_id == "sf-0443a-015"
        '''
