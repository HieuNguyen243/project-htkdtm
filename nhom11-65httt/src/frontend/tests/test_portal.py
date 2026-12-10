"""Regression coverage for the shared analysis scope and empty states."""

import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from providers.ai_service import MarketAiService
from providers.supabase_provider import SupabaseProvider


class PortalTests(unittest.TestCase):
    @patch("providers.ai_service.TV3_ML_AVAILABLE", False)
    def test_chat_remembers_scope_renders_ai_and_can_reset(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        tab_labels = [tab.label for tab in app.tabs]
        self.assertEqual(tab_labels[0:2], ["Tổng quan", "Phân tích AI"])
        self.assertEqual(tab_labels[-1], "Tra cứu tin")
        self.assertNotIn("Hỏi đáp dữ liệu", tab_labels)
        app.button(key="rag_resize").click().run()
        self.assertTrue(app.session_state["rag_expanded"])
        app.button(key="rag_resize").click().run()
        self.assertFalse(app.session_state["rag_expanded"])
        app.chat_input[0].set_value("Studio dưới 5 triệu ở Cầu Giấy").run()
        self.assertFalse(app.exception)
        app.chat_input[0].set_value("Còn Đống Đa thì sao?").run()
        self.assertFalse(app.exception)
        context = app.session_state["rag_messages"][-1]["context"]
        self.assertEqual(context["applied_filters"]["districts"], ["Đống Đa"])
        self.assertEqual(context["applied_filters"]["max_rent_vnd"], 5000000)
        app.chat_input[0].set_value("Studio dưới 0.01 triệu ở Cầu Giấy").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["rag_messages"][-1]["context"]["sample_size"], 0)
        app.chat_input[0].set_value("Yếu tố ảnh hưởng đến giá toàn thị trường").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["rag_messages"][-1]["context"]["ai_analysis"]["status"], "precomputed")
        app.button(key="rag_reset").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.session_state["rag_messages"]), 1)

    def test_slice_aggregates_use_only_selected_records(self):
        provider = SupabaseProvider(supabase_url="", supabase_anon_key="")
        rows = [r for r in provider.get_listings_list() if r["district"] == "Cầu Giấy"]
        scoped = SupabaseProvider.from_records(rows)
        stats = scoped.get_affordability_stats()
        self.assertEqual(len(scoped.get_listings_list()), 233)
        self.assertEqual(stats["valid_price_count"], 230)
        self.assertEqual(stats["under_3m_count"], 72)
        self.assertEqual(stats["under_3m_pct"], 31.3)
        self.assertEqual(scoped.get_data_quality_stats()["total_records"], 233)

    def test_model_cache_changes_when_price_changes(self):
        first = [{"listing_id": "one", "rent_vnd_month": 1000000}]
        changed = [{"listing_id": "one", "rent_vnd_month": 2000000}]
        self.assertNotEqual(MarketAiService._build_signature(first), MarketAiService._build_signature(changed))

    @patch("providers.ai_service.TV3_ML_AVAILABLE", False)
    def test_portal_filters_reset_and_person_basis(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        self.assertFalse(app.exception)
        app.selectbox(key="global_filter_district").set_value("Cầu Giấy").run()
        self.assertFalse(app.exception)
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Tin trong bộ lọc"], "233")
        self.assertEqual(metrics["Phù hợp mức ≤ 3 triệu"], "31.30%")
        self.assertTrue(any("233** / **233" in m.value for m in app.markdown))
        self.assertFalse(any(m.label == "Sai số tuyệt đối (MAE)" for m in app.metric))
        app.session_state["rag_messages"] = [{"role": "assistant", "content": "Old scope"}]
        app.session_state["rag_summary"] = "Old summary"
        app.selectbox(key="global_filter_basis").set_value("person").run()
        self.assertFalse(app.exception)
        self.assertTrue(any(m.value == "Old scope" for m in app.markdown))
        self.assertFalse(any(m.value == "Old summary" for m in app.markdown))
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Giá chào trung vị / tháng"], "—")
        app.selectbox(key="global_filter_source").set_value("mixstay").run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Chưa có tin phù hợp" in i.value for i in app.info))
        next(b for b in app.button if b.label == "Đặt lại bộ lọc").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="global_filter_district").value, "Tất cả")
        self.assertEqual(next(m.value for m in app.metric if m.label == "Tin trong bộ lọc"), "672")


if __name__ == "__main__":
    unittest.main()
