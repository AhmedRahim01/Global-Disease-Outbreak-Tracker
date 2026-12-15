
import unittest
import tempfile
from pathlib import Path

import pandas as pd

from src.profiling import (
    profile_dataframe,
    generate_report,
    load_data
)


class TestProfiling(unittest.TestCase):

    def setUp(self):
        self.df = pd.DataFrame({
            "country": [
                "Egypt", "Sudan", "Brazil", "Egypt"
            ],
            "disease": [
                "Cholera", "Cholera", None, "Cholera"
            ],
            "reports": [2, 5, 3, 2]
        })

    def test_row_count(self):
        result = profile_dataframe(self.df)
        self.assertEqual(result["rows"], 4)

    def test_column_count(self):
        result = profile_dataframe(self.df)
        self.assertEqual(result["columns"], 3)

    def test_duplicates(self):
        result = profile_dataframe(self.df)
        self.assertEqual(result["duplicates"], 1)

    def test_missing_values(self):
        result = profile_dataframe(self.df)

        self.assertEqual(
            result["missing_values"]["disease"]["count"],
            1
        )

        self.assertEqual(
            result["missing_values"]["disease"]["percentage"],
            25.0
        )

    def test_numeric_ranges(self):
        result = profile_dataframe(self.df)

        self.assertEqual(
            result["numeric_ranges"]["reports"]["min"],
            2
        )

        self.assertEqual(
            result["numeric_ranges"]["reports"]["max"],
            5
        )

    def test_generate_report(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)

            generate_report(self.df, "sample", path)

            self.assertTrue(
                (path / "sample_quality_report.md").exists()
            )

            self.assertTrue(
                (path / "figures/sample_missing.png").exists()
            )

    def test_load_csv(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.csv"

            self.df.to_csv(path, index=False)

            result = load_data(path)

            self.assertEqual(len(result), 4)


if __name__ == "__main__":
    unittest.main()
