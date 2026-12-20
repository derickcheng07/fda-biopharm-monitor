import unittest

import pandas as pd

from src.implementation import age_normalization, parse_records


class TestImplementationPartAContract(unittest.TestCase):
    def test_age_normalization_known_units(self):
        self.assertEqual(age_normalization("5", "800"), 50.0)
        self.assertEqual(age_normalization("42", "801"), 42.0)
        self.assertEqual(age_normalization("24", "802"), 2.0)
        self.assertEqual(age_normalization("365.25", "804"), 1.0)

    def test_age_normalization_rejects_missing_unit_and_invalid_ranges(self):
        self.assertIsNone(age_normalization("30", None))
        self.assertIsNone(age_normalization("30", "999"))
        self.assertIsNone(age_normalization("-2", "801"))
        self.assertIsNone(age_normalization("150", "801"))
        self.assertIsNone(age_normalization("not_a_number", "801"))

    def test_parse_records_reads_receivedate(self):
        raw = [
            {
                "safetyreportid": "10001",
                "receivedate": "20240115",
                "serious": "1",
                "patient": {
                    "patientonsetage": "50",
                    "patientonsetageunit": "801",
                    "patientsex": "2",
                    "drug": [
                        {
                            "drugcharacterization": "1",
                            "medicinalproduct": "OZEMPIC",
                            "openfda": {"generic_name": ["SEMAGLUTIDE"], "brand_name": ["OZEMPIC"]},
                        }
                    ],
                    "reaction": [{"reactionmeddrapt": "Nausea"}],
                },
            }
        ]
        df = parse_records(raw, target_generic="semaglutide", target_brand="ozempic")
        self.assertEqual(len(df), 1)
        self.assertEqual(df.loc[0, "receive_date"], pd.Timestamp("2024-01-15"))

    def test_parse_records_matches_brand_list_even_when_med_name_differs(self):
        raw = [
            {
                "safetyreportid": "10002",
                "receivedate": "20240201",
                "serious": "0",
                "patient": {
                    "patientonsetage": "40",
                    "patientonsetageunit": "801",
                    "patientsex": "1",
                    "drug": [
                        {
                            "drugcharacterization": "1",
                            "medicinalproduct": "UNKNOWN LABEL",
                            "openfda": {"generic_name": [], "brand_name": ["OZEMPIC"]},
                        }
                    ],
                    "reaction": [{"reactionmeddrapt": "Vomiting"}],
                },
            }
        ]
        df = parse_records(raw, target_generic="semaglutide", target_brand="ozempic")
        self.assertEqual(len(df), 1)
        self.assertEqual(df.loc[0, "adverse_event_pt"], "VOMITING")


if __name__ == "__main__":
    unittest.main()
