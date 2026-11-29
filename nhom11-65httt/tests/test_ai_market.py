
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "backend"))

from ai import (
    DataRepository,
    run_market_analytics,
    run_price_model,
    estimate_fair_price,
    detect_price_anomalies,
    run_market_clustering,
    ask_rag_assistant,
    summarize_slice,
)
from ai.rag_chatbot import calculate_kpis, retrieve_listings


class MarketAnalyticsTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.repository = DataRepository()
        cls.df = cls.repository.get_room_listings()

    def test_only_room_listings(self):
        self.assertEqual(len(self.df), 650)
        self.assertTrue(
            (self.df["price_basis"] == "room").all()
        )

    def test_market_analytics(self):
        result = run_market_analytics()

        self.assertEqual(
            result["overview"]["total_listings"], 650
        )
        self.assertEqual(
            result["overview"]["district_count"], 3
        )

    def test_price_model_metrics(self):
        result = run_price_model()

        self.assertEqual(result["dataset_size"], 649)
        self.assertGreater(result["random_forest"]["MAE"], 0)
        self.assertIn("R2", result["random_forest"])
        self.assertGreater(
            result["random_forest"]["R2"],
            result["baseline"]["R2"],
        )

    def test_estimate_fair_price_accepts_minimal_dict(self):
        pred = estimate_fair_price({
            "area_m2": 25.0,
            "district": "Cầu Giấy",
            "room_type": "self_contained",
            "amenities": {"air_conditioner": True, "private_bathroom": True},
        })
        self.assertGreater(pred["estimated_rent_vnd_month"], 2_000_000)

    def test_anomaly_output(self):
        result = detect_price_anomalies()

        self.assertEqual(result["total_evaluated"], 649)
        self.assertIn("anomalies", result)
        self.assertTrue(
            all("quality_warnings" in item for item in result["anomalies"][:10])
        )

    def test_clustering_has_no_singleton_cluster(self):
        result = run_market_clustering()

        self.assertIn(result["selected_k"], [3, 4])
        self.assertGreaterEqual(result["dataset_size"], 645)
        self.assertEqual(result["excluded_area_outliers"], 1)
        self.assertTrue(
            all(seg["listing_count"] >= 5 for seg in result["segments"])
        )

    def test_kpi_calculation(self):
        result = calculate_kpis(self.df)

        self.assertEqual(result["sample_size"], 650)
        self.assertIsNotNone(result["median_rent"])
        self.assertEqual(result["district_medians"]["Đống Đa"], 3_850_000)

    def test_rag_sources(self):
        sources = retrieve_listings(
            "phòng studio Cầu Giấy",
            self.df,
            top_k=6
        )

        self.assertLessEqual(len(sources), 6)

        for source in sources:
            self.assertIn("listing_id", source)
            self.assertIn("rent_vnd_month", source)

    def test_rag_fallback_and_query_filters(self):
        with patch.dict(os.environ, {}, clear=True):
            result = ask_rag_assistant(
                "Phòng studio dưới 5 triệu ở Cầu Giấy",
                api_key=""
            )

        self.assertEqual(result["status"], "fallback")
        self.assertGreater(result["sample_size"], 0)
        self.assertLess(result["sample_size"], 650)
        self.assertEqual(result["applied_filters"].get("districts"), ["Cầu Giấy"])
        self.assertEqual(result["applied_filters"].get("room_types"), ["studio_mini"])

    def test_summarize_slice_uses_real_studio_ratio(self):
        studio_df = self.df[self.df["room_type"] == "studio_mini"].copy()
        with patch.dict(os.environ, {}, clear=True):
            res = summarize_slice(studio_df, api_key="")
        joined = "\n".join(res["summary"])
        self.assertIn("104", joined)
        self.assertIn("4,800,000", joined)
        self.assertNotIn("35%", joined)

    def test_from_supabase_normalizes_jsonb_payloads(self):
        mock_rows = [
            {
                "listing_id": "phongtro123:sb1",
                "title": "Phòng khép kín Cầu Giấy",
                "description_clean": "Có điều hòa và bình nóng lạnh",
                "room_type": "self_contained",
                "area_m2": 24,
                "rent_vnd_month": 3_600_000,
                "price_basis": "room",
                "amenities_json": {"air_conditioner": True, "water_heater": True, "wifi": None},
                "fees_json": {"electricity": {"amount": 4000, "status": "known"}},
                "district": "Cầu Giấy",
                "ward": "Dịch Vọng",
                "geo_confidence": "area_only",
                "duplicate_status": "unique",
                "quality_flags_json": ["GEO_AREA_ONLY"],
            }
        ]

        class FakeResp:
            status = 200

            def read(self):
                return json.dumps(mock_rows).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return None

        with patch("urllib.request.urlopen", return_value=FakeResp()):
            repo = DataRepository.from_supabase(
                supabase_url="https://demo.supabase.co",
                supabase_anon_key="anon-demo",
            )
        self.assertEqual(repo.source_mode, "supabase_rest")
        df = repo.get_room_listings()
        self.assertEqual(len(df), 1)
        self.assertIsInstance(df.iloc[0]["amenities_json"], str)
        analytics = run_market_analytics(repository=repo)
        self.assertEqual(analytics["amenities"][0]["yes_count"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
