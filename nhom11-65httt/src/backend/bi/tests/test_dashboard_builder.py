import sys
from pathlib import Path
import unittest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "superset")
)

from build_dashboards import BATCH_DATASETS, dashboard_dataset_names, form, metric


class DashboardDatasetTests(unittest.TestCase):
    def test_batch_history_uses_batch_views_and_shared_audit_view(self):
        names = dashboard_dataset_names(batch_history=True)

        self.assertEqual(names["P"], "vw_batch_market_price")
        self.assertEqual(names["A"], "vw_batch_affordability")
        self.assertEqual(names["Q"], "vw_batch_listing_quality")
        self.assertEqual(names["B"], "vw_import_batch_quality")

    def test_legacy_mode_remains_explicitly_available(self):
        names = dashboard_dataset_names()

        self.assertEqual(names["P"], "vw_market_price")
        self.assertEqual(names["A"], "vw_affordability")
        self.assertEqual(names["Q"], "vw_listing_quality")

    def test_batch_market_and_affordability_charts_filter_to_room_basis(self):
        for dataset_name in (BATCH_DATASETS["P"], BATCH_DATASETS["A"]):
            chart = {
                "ds": dataset_name,
                "extra": [],
                "fmt": ",.0f",
                "typ": "big_number_total",
                "metrics": [metric("COUNT(*)", "Listings")],
            }

            filters = form(chart, 1)["adhoc_filters"]
            room_filters = [
                item for item in filters
                if item.get("subject") == "price_basis"
            ]

            self.assertEqual(len(room_filters), 1)
            self.assertEqual(room_filters[0]["comparator"], ["room"])


if __name__ == "__main__":
    unittest.main()
