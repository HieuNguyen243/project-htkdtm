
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
    detect_price_anomalies,
    run_market_clustering,
    ask_rag_assistant,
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

    def test_anomaly_output(self):
        result = detect_price_anomalies()

        self.assertEqual(result["total_evaluated"], 649)
        self.assertIn("anomalies", result)

    def test_clustering(self):
        result = run_market_clustering()

        self.assertIn(result["selected_k"], [3, 4])
        self.assertEqual(result["dataset_size"], 649)

    def test_kpi_calculation(self):
        result = calculate_kpis(self.df)

        self.assertEqual(result["sample_size"], 650)
        self.assertIsNotNone(result["median_rent"])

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

    def test_rag_fallback_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            result = ask_rag_assistant(
                "Giá thuê phòng trọ hiện nay như thế nào?",
                api_key=""
            )

        self.assertIn(result["status"], ["fallback", "success"])
        self.assertEqual(result["sample_size"], 650)


if __name__ == "__main__":
    unittest.main(verbosity=2)
