"""Offline checks for the any-address path (no network)."""
import os
import unittest

from services.api import assessment, ondemand


class TestOnDemand(unittest.TestCase):
    def test_parse_address(self):
        self.assertEqual(ondemand.parse_address("4950 California Street, San Francisco, CA 94118"),
                         {"number": "4950", "street": "CALIFORNIA", "type": "ST"})
        self.assertEqual(ondemand.parse_address("565 8th Ave"), {"number": "565", "street": "08TH", "type": "AVE"})
        self.assertEqual(ondemand.parse_address("98 Cervantes Blvd")["type"], "BLVD")
        self.assertEqual(ondemand.parse_address("1450-1448 Cole St")["number"], "1450")
        self.assertIsNone(ondemand.parse_address("California St"))
        self.assertIsNone(ondemand.parse_address(""))

    def test_parcel_ids(self):
        self.assertEqual(ondemand.parcel_to_id("1371024"), "sf-1371-024")
        self.assertEqual(ondemand.parcel_to_id("0443A015"), "sf-0443a-015")
        self.assertEqual(ondemand.parcel_to_id("0509006A"), "sf-0509-006a")
        self.assertIsNone(ondemand.parcel_to_id("12"))
        self.assertEqual(ondemand._title("1205 10TH AVE"), "1205 10th Ave")

    def test_bad_id_is_not_built(self):
        with self.assertRaises(ondemand.NotFound):
            ondemand.get_building("../etc/passwd")

    def test_prepared_file_wins(self):
        path = assessment.building_file("sf-1371-024")
        self.assertTrue(path and os.path.exists(path) and not path.startswith(assessment.ONDEMAND_DIR))
        self.assertIsNone(assessment.building_file("sf-9999-999"))


class TestPermitChecks(unittest.TestCase):
    def test_sills_need_a_completed_bolting_permit(self):
        from services.api import site_checks as sc
        done = {"permit_number": "9008337", "description": "install foundation bolt at front mudsill, plywood wall",
                "status": "complete", "completed_date": "1990-07-25"}
        self.assertEqual(sc.wood_sills([done])[0], "C")
        self.assertIsNone(sc.wood_sills([{**done, "status": "issued", "completed_date": None}]))
        self.assertIsNone(sc.wood_sills([{**done, "description": "replace deadbolt on front door"}]))
        self.assertIsNone(sc.cripple_walls([done]))
        self.assertIsNone(sc.hillside_site(None))
        self.assertIsNone(sc.adjacent_buildings(None, 10, "1371/024"))


class TestBuildingHistory(unittest.TestCase):
    def test_counts_and_open_items(self):
        from unittest import mock
        from services.api import site_checks as sc
        cmp = [{"complaint_number": "2", "date_filed": "2026-01-23T00:00:00.000", "receiving_division": "Housing Inspection Services", "status": "Active"},
               {"complaint_number": "1", "date_filed": "2011-05-16T00:00:00.000", "receiving_division": "Building Inspection", "status": "Not Active"}]
        nov = [{"complaint_number": "9", "date_filed": "2020-02-01T00:00:00.000", "nov_category_description": "building section", "status": "active"},
               {"complaint_number": "9", "date_filed": "2020-02-01T00:00:00.000", "nov_category_description": "plumbing and electrical section", "status": "not active"}]
        fake = mock.Mock(quote=lambda v: f"'{v}'", dataset_page=lambda d: d,
                         query=lambda ds, **kw: (cmp if ds == sc.COMPLAINTS else nov, None))
        with mock.patch.object(sc, "_pipeline", return_value=(None, None, fake)):
            h = sc.building_history("1371/024")
        self.assertEqual((h["complaints"]["total"], h["complaints"]["open"], h["complaints"]["since"]), (2, 1, "2011"))
        self.assertEqual((h["violations"]["notices"], h["violations"]["items"], h["violations"]["open_items"]), (1, 2, 1))
        self.assertEqual(h["complaints"]["recent"][0], {"date": "2026-01-23", "text": "Housing Inspection Services", "open": True})
        self.assertIsNone(sc.building_history(None))
        with mock.patch.object(sc, "_pipeline", side_effect=OSError):
            self.assertIsNone(sc.building_history("1371/024"))


if __name__ == "__main__":
    unittest.main()
