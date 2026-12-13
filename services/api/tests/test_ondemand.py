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


if __name__ == "__main__":
    unittest.main()
