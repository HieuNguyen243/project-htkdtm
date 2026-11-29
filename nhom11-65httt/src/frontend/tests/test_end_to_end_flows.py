"""End-to-end flow tests covering TV4-08 user journeys and edge cases."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parents[1]
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from providers import MockDataProvider, RealDataProvider  # noqa: E402
from state import (  # noqa: E402
    DEFAULT_PREFERENCES,
    add_to_compare,
    init_session_state,
    mark_stale_if_modified,
    record_search_result,
)
from ui.components import (  # noqa: E402
    count_missing_fields,
    format_quality_flags,
    has_usable_coordinates,
)


class EndToEndFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = MockDataProvider()
        self.session: dict = {}
        init_session_state(self.session)

    def test_full_journey_search_detail_compare_and_modify(self) -> None:
        prefs = {
            "budget_vnd": 4_000_000,
            "price_basis": "room",
            "occupants": 1,
            "top_k": 10,
        }
        resp = self.provider.recommend(prefs, profile_id="tlu_under_4m")
        self.assertEqual(resp.status, "ok")
        self.assertEqual(len(resp.items), 4)

        record_search_result(self.session, prefs, resp)
        self.assertFalse(self.session["results_stale"])

        # Open detail for MOCK-006 (missing deposit, missing area, missing fees, suspected_duplicate)
        detail = self.provider.get_listing_by_id("MOCK-006")
        self.assertIsNotNone(detail)
        assert detail is not None
        self.assertGreaterEqual(count_missing_fields(detail), 3)
        flags = format_quality_flags(detail["quality_flags"])
        self.assertTrue(any("trùng lặp" in f for f in flags))

        # Add 2 rooms to compare
        ok1, _ = add_to_compare(self.session, "MOCK-001")
        ok2, _ = add_to_compare(self.session, "MOCK-006")
        self.assertTrue(ok1 and ok2)

        # Modify criteria without re-searching -> results must be flagged stale
        modified_prefs = dict(prefs, budget_vnd=2_500_000)
        self.assertTrue(mark_stale_if_modified(self.session, modified_prefs))

    def test_utc_profile_handles_missing_coordinates_and_mixed_basis(self) -> None:
        prefs = {
            "budget_vnd": 4_500_000,
            "price_basis": "room",
            "occupants": 2,
            "top_k": 10,
        }
        resp = self.provider.recommend(prefs, profile_id="utc_studio_or_shared")
        self.assertEqual(resp.status, "ok")
        self.assertEqual(len(resp.items), 3)

        # MOCK-003 has missing coordinates -> must not be plotted on map
        mock_003 = self.provider.get_listing_by_id("MOCK-003")
        assert mock_003 is not None
        self.assertFalse(has_usable_coordinates(mock_003))

        # MOCK-007 has exact coordinates -> usable for map
        mock_007 = self.provider.get_listing_by_id("MOCK-007")
        assert mock_007 is not None
        self.assertTrue(has_usable_coordinates(mock_007))

    def test_real_provider_with_connected_tv3_callable(self) -> None:
        sample_csv = FRONTEND_DIR / "fixtures" / "sample_listings.csv"

        def fake_tv3(preferences: dict, listings: list[dict]) -> dict:
            del preferences
            return {
                "status": "ok",
                "version": "tv3-real-1.0",
                "candidate_count": len(listings),
                "items": [{"listing_id": listings[0]["listing_id"], "rank": 1, "score": 0.95}],
            }

        real = RealDataProvider(listings_path=sample_csv, recommender_fn=fake_tv3)
        resp = real.recommend({"budget_vnd": 4_000_000, "price_basis": "room", "occupants": 1, "top_k": 5})
        self.assertEqual(resp.status, "ok")
        self.assertFalse(resp.is_mock)
        self.assertEqual(resp.items[0]["listing"]["listing_id"], "MOCK-001")

    def test_real_provider_maps_form_to_tv3_and_joins_ranked_results(self) -> None:
        provider = RealDataProvider()
        query = dict(DEFAULT_PREFERENCES, district="Tất cả", filter_capacity=False,
                     must_have_amenities=["wifi"], top_k=3)
        response = provider.recommend(query)
        self.assertEqual(response.status, "ok", response.errors)
        self.assertFalse(response.is_mock)
        self.assertEqual(len(response.items), 3)
        self.assertGreaterEqual(response.candidate_count, 3)
        self.assertEqual([item["rank"] for item in response.items], [1, 2, 3])
        for item in response.items:
            listing = item["listing"]
            self.assertIs(listing, provider.get_listing_by_id(listing["listing_id"]))
            self.assertEqual(listing["price_basis"], "room")
            self.assertLessEqual(listing["rent_vnd_month"], query["budget_vnd"])
            self.assertIs(listing["amenities"]["wifi"], True)
            self.assertIn("cost", item["score_components"])
            self.assertTrue(item["reasons"])

        no_match = provider.recommend(dict(query, budget_vnd=1))
        self.assertEqual(no_match.status, "no_match")
        self.assertEqual(no_match.items, [])


if __name__ == "__main__":
    unittest.main()
