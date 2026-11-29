"""Unit tests for UI formatting helpers: fees, 3-state amenities, URL safety, coordinates, and catalogs."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

FRONTEND_DIR = Path(__file__).resolve().parents[1]
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from config import DEFAULT_SUPERSET_URL, SUPERSET_DASHBOARDS
from providers.ai_service import MarketAiService
from providers.supabase_provider import SupabaseProvider
from ui.components import (
    GEO_CONFIDENCE_LABELS,
    build_amenity_rows,
    check_superset_health,

    count_missing_fields,
    format_amenity_state,
    format_deposit,
    format_fees_breakdown,
    format_price_with_basis,
    format_quality_flags,
    format_room_type,
    has_usable_coordinates,
    is_safe_http_url,
)


class UiHelperTests(unittest.TestCase):
    def test_missing_fees_never_become_zero(self) -> None:
        rows = format_fees_breakdown({})
        self.assertEqual(rows[0][1], "Chưa có dữ liệu")

    def test_nested_fees_breakdown_tv1_standard(self) -> None:
        tv1_fees = {
            "electricity": {"amount": 4000, "status": "known", "unit": "vnd_per_kwh"},
            "water": {"amount": 35000, "status": "known", "unit": "vnd_per_m3"},
            "service": {"amount": 180000, "status": "known", "unit": "vnd_per_person_month"},
            "parking": {"amount": None, "status": "free", "unit": None},
            "internet": {"amount": None, "status": "unknown", "unit": None},
        }
        rows = format_fees_breakdown(tv1_fees)
        row_dict = dict(rows)
        self.assertIn("Tiền điện", row_dict)
        self.assertIn("4.000 đ/kWh", row_dict["Tiền điện"])
        self.assertIn("Tiền nước", row_dict)
        self.assertIn("35.000 đ/m³", row_dict["Tiền nước"])
        self.assertIn("Phí gửi xe", row_dict)
        self.assertEqual(row_dict["Phí gửi xe"], "Miễn phí")
        self.assertIn("Internet/Wi-Fi", row_dict)
        self.assertEqual(row_dict["Internet/Wi-Fi"], "Chưa rõ / Thỏa thuận")

    def test_nested_fees_all_unknown_flags_missing(self) -> None:
        unknown_fees = {
            "electricity": {"amount": None, "status": "unknown", "unit": None},
            "water": {"amount": None, "status": "unknown", "unit": None},
            "service": {"amount": None, "status": "unknown", "unit": None},
            "parking": {"amount": None, "status": "unknown", "unit": None},
            "internet": {"amount": None, "status": "unknown", "unit": None},
        }
        rows = format_fees_breakdown(unknown_fees)
        self.assertEqual(rows[0][1], "Chưa có thông tin biểu phí cụ thể")

    def test_deposit_kept_separate_and_formatted(self) -> None:
        self.assertEqual(format_deposit(None, None), "Chưa có dữ liệu")
        self.assertIn("3.200.000 đ", format_deposit(3_200_000, 1.0))

    def test_price_basis_distinguishes_room_vs_person(self) -> None:
        self.assertIn("/phòng/tháng", format_price_with_basis(3_200_000, "room"))
        self.assertIn("/người/tháng", format_price_with_basis(1_500_000, "person"))

    def test_amenities_three_states(self) -> None:
        self.assertEqual(format_amenity_state(True), "Có")
        self.assertEqual(format_amenity_state(False), "Không có")
        self.assertEqual(format_amenity_state(None), "Chưa biết")

    def test_safe_http_url_rejects_javascript(self) -> None:
        self.assertTrue(is_safe_http_url("https://phongtro123.com/sample"))
        self.assertFalse(is_safe_http_url("javascript:alert(1)"))
        self.assertFalse(is_safe_http_url(""))

    def test_coordinates_reject_zero_zero_and_unknown(self) -> None:
        self.assertFalse(has_usable_coordinates({"latitude": 0.0, "longitude": 0.0, "geo_confidence": "exact"}))
        self.assertFalse(has_usable_coordinates({"latitude": 21.0, "longitude": 105.8, "geo_confidence": "unknown"}))
        self.assertFalse(has_usable_coordinates({"latitude": 21.0, "longitude": 105.8, "geo_confidence": "area_only"}))

    def test_geo_confidence_mapping_standard_tv1(self) -> None:
        for code in ("confirmed", "approximate", "area_only", "unknown"):
            self.assertIn(code, GEO_CONFIDENCE_LABELS)

    def test_quality_flags_mapping_catalog_uppercase(self) -> None:
        flags = ["GEO_AREA_ONLY", "MISSING_POSTED_AT", "POSSIBLE_DUPLICATE", "CONTACT_REDACTED"]
        labels = format_quality_flags(flags)
        self.assertEqual(len(labels), 4)
        self.assertTrue(any("khu vực" in l.lower() for l in labels))
        self.assertTrue(any("trùng lặp" in l.lower() for l in labels))

    def test_count_missing_fields_strict_tv1_rules(self) -> None:
        # Fully missing listing
        listing_bad = {
            "area_m2": None,
            "deposit_vnd": None,
            "deposit_months": None,
            "fees_json": json.dumps({"electricity": {"status": "unknown"}}),
            "geo_confidence": "area_only",
            "amenities_json": json.dumps({k: None for k in ["air_conditioner", "wifi"]}),
        }
        self.assertEqual(count_missing_fields(listing_bad), 5)

        # Well-formed listing
        listing_good = {
            "area_m2": 25.0,
            "deposit_vnd": 3_500_000,
            "deposit_months": 1.0,
            "fees_json": json.dumps({"electricity": {"amount": 4000, "status": "known"}}),
            "geo_confidence": "confirmed",
            "latitude": 21.01,
            "longitude": 105.82,
            "amenities_json": json.dumps({"air_conditioner": True, "wifi": True}),
        }
        self.assertEqual(count_missing_fields(listing_good), 0)

    def test_superset_dashboard_config_matches_tv2_slugs(self) -> None:
        self.assertEqual(DEFAULT_SUPERSET_URL, "http://localhost:8089")
        slugs = [d["slug"] for d in SUPERSET_DASHBOARDS]
        self.assertEqual(slugs, ["phongtro-market", "phongtro-affordability", "phongtro-quality"])

    def test_superset_health_check_rejects_malformed_url(self) -> None:
        self.assertFalse(check_superset_health("not-a-valid-url"))
        self.assertFalse(check_superset_health("ftp://localhost:8089"))

    def test_supabase_provider_local_fallback(self) -> None:
        sb = SupabaseProvider(supabase_url="", supabase_anon_key="")
        listings = sb.get_listings_dict()
        self.assertGreaterEqual(len(listings), 600)
        summary = sb.get_market_summary()
        self.assertGreater(len(summary), 0)
        dist_summary = {r["district"]: r for r in sb.get_district_summary()}
        self.assertEqual(dist_summary["Đống Đa"]["median_rent"], 3_850_000)
        self.assertEqual(dist_summary["Cầu Giấy"]["median_rent"], 3_800_000)
        self.assertEqual(dist_summary["Thanh Xuân"]["median_rent"], 3_800_000)
        aff = sb.get_affordability_stats()
        self.assertIn("under_3m_pct", aff)
        dq = sb.get_data_quality_stats()
        self.assertEqual(dq["missing_area_count"], 1)
        self.assertEqual(dq["missing_fees_count"], 340)

    def test_ai_service_valuation_and_rag(self) -> None:
        sb = SupabaseProvider(supabase_url="", supabase_anon_key="")
        all_rows = sb.get_listings_list()
        ai = MarketAiService(all_rows)
        metrics = ai.get_model_evaluation_metrics()
        self.assertIn("mae_vnd", metrics)
        self.assertGreater(metrics["r2_score"], metrics["baseline_r2"])
        self.assertGreater(metrics["r2_score"], 0.25)

        clusters = ai.get_market_clusters()
        self.assertGreaterEqual(len(clusters), 3)
        self.assertTrue(all(c["count"] >= 5 for c in clusters))

        fair = ai.estimate_fair_price(
            area_m2=25.0,
            district="Cầu Giấy",
            room_type="self_contained",
            amenities={"air_conditioner": True, "private_bathroom": True},
        )
        self.assertGreater(fair["fair_price_vnd"], 2_500_000)

        rag = ai.ask_rag_assistant("Giá phòng trung vị ở Cầu Giấy là bao nhiêu?", all_rows, gemini_api_key="")
        self.assertIn("answer", rag)
        self.assertIn("context", rag)
        self.assertGreater(rag["context"]["sample_size"], 0)
        self.assertEqual(rag["context"]["sample_size"], 230)

        studio_rows = [r for r in all_rows if r.get("room_type") == "studio_mini"]
        studio_summary = ai.summarize_slice(studio_rows, gemini_api_key="")
        self.assertIn("104", studio_summary)
        self.assertTrue("4,800,000" in studio_summary or "4.800.000" in studio_summary)
        self.assertIn("2.9%", studio_summary)
        self.assertNotIn("Khoảng 35%", studio_summary)

    def test_ai_service_reports_insufficient_slice_honestly(self) -> None:
        sb = SupabaseProvider(supabase_url="", supabase_anon_key="")
        person_rows = [r for r in sb.get_listings_list() if r.get("price_basis") == "person"]
        ai = MarketAiService(person_rows)
        metrics = ai.get_model_evaluation_metrics()
        self.assertEqual(metrics["status"], "insufficient_data")
        self.assertEqual(metrics["sample_size"], 0)
        self.assertIsNone(metrics["r2_score"])

    def test_supabase_provider_parses_live_rest_mart_contracts(self) -> None:
        mock_payloads = {
            "mart_listings": [
                {
                    "listing_id": "phongtro123:999001",
                    "source_name": "phongtro123",
                    "source_url": "https://phongtro123.com/999001",
                    "title": "Phòng khép kín mẫu từ Supabase",
                    "description_clean": "Có điều hòa, nóng lạnh",
                    "room_type": "self_contained",
                    "area_m2": 24.0,
                    "rent_vnd_month": 3_600_000,
                    "price_basis": "room",
                    "deposit_vnd": None,
                    "deposit_months": None,
                    "fees_json": {"electricity": {"amount": 4000, "status": "known", "unit": "vnd_per_kwh"}},
                    "amenities_json": {"air_conditioner": True, "wifi": None},
                    "district": "Đống Đa",
                    "ward": "Láng Hạ",
                    "address_clean": "Láng Hạ, Đống Đa",
                    "geo_confidence": "area_only",
                    "duplicate_status": "suspected",
                    "quality_flags_json": ["GEO_AREA_ONLY", "POSSIBLE_DUPLICATE"],
                    "posted_date": None,
                    "collected_at": "2026-11-29T10:00:00+07:00",
                }
            ],
            "mart_market_summary": [
                {
                    "district": "Đống Đa",
                    "room_type": "self_contained",
                    "price_basis": "room",
                    "listing_count": 50,
                    "valid_price_count": 50,
                    "min_rent": 2_800_000,
                    "avg_rent": 3_750_000,
                    "median_rent": 3_600_000,
                    "max_rent": 5_500_000,
                    "median_rent_per_m2": 150_000,
                },
                {
                    "district": "Đống Đa",
                    "room_type": "shared_place",
                    "price_basis": "person",
                    "listing_count": 5,
                    "valid_price_count": 5,
                    "min_rent": 1_200_000,
                    "avg_rent": 1_500_000,
                    "median_rent": 1_500_000,
                    "max_rent": 1_800_000,
                    "median_rent_per_m2": None,
                },
            ],
            "mart_affordability_by_district": [
                {
                    "district": "Thanh Xuân",
                    "price_basis": "room",
                    "total_listings": 210,
                    "valid_price_count": 210,
                    "under_2m_count": 20,
                    "under_2m_pct": "9.52",
                    "under_3m_count": 75,
                    "under_3m_pct": "35.71",
                    "under_4m_count": 130,
                    "under_4m_pct": "61.90",
                    "under_5m_count": 180,
                    "under_5m_pct": "85.71",
                    "listings_with_deposit_count": 10,
                    "listings_with_deposit_pct": "4.76",
                }
            ],
            "mart_data_quality_by_source": [
                {
                    "source_name": "phongtro123",
                    "total_records": 542,
                    "missing_ward_count": 60,
                    "missing_ward_pct": "11.07",
                    "missing_posted_count": 0,
                    "missing_posted_pct": "0.00",
                    "missing_fees_count": 250,
                    "missing_fees_pct": "46.13",
                    "missing_amenities_count": 20,
                    "missing_amenities_pct": "3.69",
                    "suspected_duplicate_count": 50,
                    "suspected_duplicate_pct": "9.23",
                }
            ],
        }

        class FakeResp:
            status = 200

            def __init__(self, payload: object) -> None:
                self._raw = json.dumps(payload).encode("utf-8")

            def read(self) -> bytes:
                return self._raw

            def __enter__(self) -> "FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: object, timeout: float = 5.0) -> FakeResp:
            del timeout
            url = getattr(req, "full_url", str(req))
            for table, payload in mock_payloads.items():
                if f"/rest/v1/{table}?" in url:
                    return FakeResp(payload)
            return FakeResp([])

        sb = SupabaseProvider(supabase_url="https://demo.supabase.co", supabase_anon_key="anon-demo")
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            rows = sb.get_listings_list()
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["fees"]["electricity"]["amount"], 4000)
            self.assertIn("POSSIBLE_DUPLICATE", rows[0]["quality_flags"])
            self.assertEqual(sb.get_status_summary()["connection_mode"], "supabase_rest")

            summary = sb.get_market_summary(price_basis="room")
            self.assertEqual(len(summary), 1)
            self.assertEqual(summary[0]["room_type_label"], "Phòng khép kín")

            aff_d = sb.get_affordability_by_district(price_basis="room")
            self.assertEqual(aff_d[0]["under_3m_pct"], 35.71)

            dq_s = sb.get_data_quality_by_source()
            self.assertEqual(dq_s[0]["source_name"], "phongtro123")


if __name__ == "__main__":
    unittest.main()
