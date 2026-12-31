"""Prevent silent country, month or unit substitutions in the comparison."""
import hashlib
import unittest

from extract import select
from level import DEFAULT, read_series


def snapshot():
    dates = [f"{year}-{month:02}" for year in range(2000, 2026) for month in range(1, 13)]
    # Reverse both the geography and month positions to check JSON-stat indexing.
    axes = dict(freq=["M"], unit=["RCH_A"], coicop=["CP00"], geo=["FR", "DE"],
                time=dates[::-1])
    return {
        "id": list(axes),
        "size": list(map(len, axes.values())),
        "dimension": {name: {"category": {"index": {key: i for i, key in enumerate(keys)}}}
                      for name, keys in axes.items()},
        "value": {str(i): i / 10 for i in range(624)},
    }


class ExtractionChecks(unittest.TestCase):
    def test_pinned_german_series(self):
        path = DEFAULT.with_name("de_hicp.csv")
        self.assertEqual(hashlib.sha256(path.read_text().encode()).hexdigest(),
                         "62313aac5ddd46a207b18d9ff24e29408f4a4892018e296adb38a0c2a35fb6fd")
        series = list(read_series(path))
        self.assertEqual(len(series), 312)
        self.assertEqual(series[0], ("2000-01", 1.7))
        self.assertEqual(series[-1], ("2025-12", 2.0))
        self.assertTrue(all(x is not None for _, x in series))

    def test_default_and_selected_series(self):
        doc = snapshot()
        self.assertEqual(list(select(doc))[0], ("2000-01", 31.1))
        self.assertEqual(list(select(doc, "DE"))[-1], ("2025-12", 31.2))
        with self.assertRaisesRegex(ValueError, "geo"):
            list(select(doc, "XX"))

    def test_status_is_country_specific(self):
        doc = snapshot()
        doc["status"] = {"312": "p"}
        self.assertEqual(len(list(select(doc))), 312)
        with self.assertRaisesRegex(ValueError, "DE status flag for 2025-12"):
            list(select(doc, "DE"))

    def test_invalid_values_and_duplicate_time_index(self):
        doc = snapshot()
        for bad in (None, float("nan"), True, "2.5"):
            doc["value"]["312"] = bad
            with self.assertRaisesRegex(ValueError, "Invalid DE reading"):
                list(select(doc, "DE"))
        doc["dimension"]["time"]["category"]["index"]["2025-12"] = 1
        with self.assertRaisesRegex(ValueError, "time index"):
            list(select(doc))
