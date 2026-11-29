import json
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src" / "backend"))
from recommender import recommend
from recommender.scoring import score_listing

ROOT = Path(__file__).resolve().parents[1]

class RecommenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.listings = json.loads((ROOT / "fixtures/sample_listings.json").read_text(encoding="utf-8"))
        cls.preferences = json.loads((ROOT / "fixtures/sample_preferences.json").read_text(encoding="utf-8"))
        cls.config = json.loads((ROOT / "config" / "default_config.json").read_text(encoding="utf-8"))
    def test_budget_filter(self):
        result = recommend(self.listings, self.preferences, self.config)
        ids = [x["listing_id"] for x in result["recommendations"]]
        self.assertNotIn("C", ids)

    def test_required_amenity_unknown_does_not_pass(self):
        data = [dict(self.listings[0], amenities={"wifi": None})]
        result = recommend(data, self.preferences, self.config)
        self.assertEqual(result["eligible_count"], 0)

    def test_deterministic_order(self):
        first = recommend(self.listings, self.preferences, self.config)
        second = recommend(list(reversed(self.listings)), self.preferences, self.config)
        self.assertEqual(
            [x["listing_id"] for x in first["recommendations"]],
            [x["listing_id"] for x in second["recommendations"]]
        )

    def test_invalid_budget(self):
        prefs = dict(self.preferences, budget_vnd=0)
        with self.assertRaises(ValueError):
            recommend(self.listings, prefs, self.config)

    def test_invalid_top_k(self):
        prefs = dict(self.preferences, top_k=0)
        with self.assertRaises(ValueError):
            recommend(self.listings, prefs, self.config)

    def test_no_results(self):
        prefs = dict(self.preferences, budget_vnd=100000)
        result = recommend(self.listings, prefs, self.config)
        self.assertEqual(result["recommendations"], [])

    def test_expected_example_scores(self):
        # Reference example from the assignment: A=66, B=48.
        a = {
            "price_vnd": 2400000, "distance_km": 0.4,
            "amenities": {"wifi": True, "parking": True},
            "observed_at": "2026-11-26", "area_m2": 20,
            "address": "A"
        }
        b = {
            "price_vnd": 1800000, "distance_km": 1.6,
            "amenities": {"wifi": True, "parking": False},
            "observed_at": "2026-11-26", "area_m2": 20,
            "address": "B"
        }
        prefs = dict(self.preferences, budget_vnd=3000000, as_of="2026-11-29")
        config = dict(self.config, completeness_fields=[
            "price_vnd", "area_m2", "address", "distance_km", "observed_at", "amenities"
        ])
        # This sample date yields freshness 0.9; completeness is 1.
        self.assertEqual(score_listing(a, prefs, config)["score"], 66.0)
        self.assertEqual(score_listing(b, prefs, config)["score"], 48.0)

if __name__ == "__main__":
    unittest.main()
