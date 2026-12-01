import unittest

from api.garmin_vo2max import extract_vo2max


class ExtractVo2maxTest(unittest.TestCase):
    def test_prefers_cycling_over_generic(self):
        payload = [{"generic": {"vo2MaxPreciseValue": 50.2}, "cycling": {"vo2MaxPreciseValue": 53.4}}]
        self.assertEqual(extract_vo2max(payload), {"value": 53.4, "sport": "cycling"})

    def test_falls_back_to_generic(self):
        payload = [{"generic": {"vo2MaxValue": 50}, "cycling": None}]
        self.assertEqual(extract_vo2max(payload), {"value": 50.0, "sport": "generic"})

    def test_dict_payload_and_precise_first(self):
        payload = {"generic": {"vo2MaxPreciseValue": 51.26, "vo2MaxValue": 51}}
        self.assertEqual(extract_vo2max(payload), {"value": 51.3, "sport": "generic"})

    def test_list_takes_most_recent(self):
        payload = [{"generic": {"vo2MaxValue": 48}}, {"generic": {"vo2MaxValue": 50}}]
        self.assertEqual(extract_vo2max(payload)["value"], 50.0)

    def test_implausible_or_missing_is_none(self):
        self.assertIsNone(extract_vo2max([{"generic": {"vo2MaxValue": 5}}]))
        self.assertIsNone(extract_vo2max([{"generic": {"vo2MaxValue": 500}}]))
        self.assertIsNone(extract_vo2max([{"generic": {"vo2MaxValue": True}}]))
        self.assertIsNone(extract_vo2max([{"generic": {"vo2MaxValue": None}}]))
        self.assertIsNone(extract_vo2max([]))
        self.assertIsNone(extract_vo2max({}))
        self.assertIsNone(extract_vo2max(None))
        self.assertIsNone(extract_vo2max("52"))


if __name__ == "__main__":
    unittest.main()
