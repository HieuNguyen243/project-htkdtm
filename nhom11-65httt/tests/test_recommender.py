import json
import subprocess
import unittest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src" / "backend"))
from evaluation.metrics import ndcg_at_k
from recommender import recommend
from recommender.scoring import score_listing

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

    def test_default_api_accepts_tv1_csv_fields_and_keeps_representatives(self):
        row = {
            "listing_id": "demo:A", "rent_vnd_month": "2400000", "price_basis": "room",
            "max_occupants": "2", "collected_at": "2026-11-26T10:00:00+07:00",
            "address_clean": "A", "amenities_json": '{"wifi":true,"parking":null}',
            "room_type": "studio_mini", "record_status": "accepted",
            "duplicate_status": "confirmed", "is_representative": "true",
        }
        rows = [
            row, dict(row, listing_id="demo:B", is_representative="false"),
            dict(row, listing_id="demo:C", record_status="needs_review"),
            dict(row, listing_id="demo:D", amenities_json='{"wifi":null}'),
            dict(row, listing_id="demo:E", max_occupants=""),
        ]
        query = {"budget_vnd": 2500000, "required_amenities": ["wifi"], "occupants": 2, "as_of": "2026-11-29"}
        result = recommend(rows, query)
        self.assertEqual(result["eligible_count"], 1)
        match, = result["recommendations"]
        self.assertEqual(match["listing_id"], "demo:A")
        self.assertEqual(match["components"]["freshness"], 0.9)
        self.assertEqual(match["listing"]["address"], "A")
        self.assertNotIn("price_vnd", row)

    def test_non_positive_prices_are_rejected(self):
        prices = [0, -100000, "0", "-1", True, "NaN"]
        rows = [dict(self.listings[0], price_vnd=price) for price in prices]
        result = recommend(rows, self.preferences)
        self.assertEqual(result["eligible_count"], 0)
        self.assertEqual(result["rejected_count"], len(prices))

    def test_missing_distance_cannot_improve_rank(self):
        known = dict(self.listings[0], distance_km=1.9)
        missing = dict(known, listing_id="missing", distance_km=None)
        query = dict(self.preferences, radius_km=None)
        first, second = recommend([missing, known], query)["recommendations"]
        self.assertEqual(first["listing_id"], known["listing_id"])
        self.assertGreater(first["score"], second["score"])
        self.assertEqual(first["effective_weights"], second["effective_weights"])
        self.assertEqual(second["components"]["location"], 0)
        self.assertTrue(second["explanation"]["tradeoffs"])

    def test_ndcg_is_normalized_at_requested_cutoff(self):
        labels = {"A": 3, "B": 2}
        self.assertEqual(ndcg_at_k(["A", "B"], labels, 2), 1)
        self.assertAlmostEqual(ndcg_at_k(["B", "A"], labels, 1), 3 / 7)
        self.assertIsNone(ndcg_at_k(["A"], {"A": 0}))

    def test_evaluation_script_can_run_directly(self):
        completed = subprocess.run(
            [sys.executable, "-I", "-X", "utf8", str(ROOT / "evaluation" / "run_evaluation.py")],
            check=True, capture_output=True, encoding="utf-8",
        )
        self.assertIn("A 66.0", completed.stdout)
        self.assertIn("B 48.0", completed.stdout)

if __name__ == "__main__":
    unittest.main()
