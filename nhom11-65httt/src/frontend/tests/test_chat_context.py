"""Conversation, AI grounding, and empty-result regressions."""

import unittest
from unittest.mock import Mock, patch

from providers.ai_service import MarketAiService
from providers.supabase_provider import SupabaseProvider
from ai.rag_chatbot import ask_rag_assistant
from ai.corpus_index import retrieve_crawl


class ChatContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = SupabaseProvider(supabase_url="", supabase_anon_key="").get_listings_list()
        cls.service = MarketAiService(cls.rows)

    def ask(self, query, history=None, rows=None):
        return self.service.ask_rag_assistant(query, self.rows if rows is None else rows,
                                              gemini_api_key="", history=history)

    def test_chat_ignores_ui_subset_and_indexes_historical_crawl(self):
        full = self.ask("Giá thuê toàn thị trường")
        subset = self.ask("Giá thuê toàn thị trường", rows=self.rows[:1])
        self.assertEqual(subset["context"]["sample_size"], full["context"]["sample_size"])
        self.assertGreater(subset["context"]["sample_size"], 1)
        self.assertEqual(subset["context"]["indexed_count"], 698)
        historical = retrieve_crawl("thuephongtro:167705")
        self.assertEqual(historical["results"][0]["listing_id"], "thuephongtro:167705")
        self.assertEqual(historical["results"][0]["record_status"], "historical")

    def test_historical_listing_answer_and_unknown_id(self):
        found = self.ask("Cho tôi xem tin thuephongtro:167705")
        self.assertEqual(found["status"], "success")
        self.assertIn("expired", found["answer"])
        self.assertEqual(found["context"]["representative_listings"][0]["listing_id"],
                         "thuephongtro:167705")
        missing = self.ask("Cho tôi xem tin thuephongtro:99999999")
        self.assertEqual(missing["status"], "empty")
        self.assertEqual(missing["context"]["representative_listings"], [])

    def test_followup_replaces_district_and_preserves_budget_and_type(self):
        first = self.ask("Studio dưới 5 triệu ở Cầu Giấy")
        history = [{"role": "user", "content": "Studio dưới 5 triệu ở Cầu Giấy"},
                   {"role": "assistant", "content": first["answer"], "context": first["context"]}]
        second = self.ask("Còn Đống Đa thì sao?", history)
        scope = second["context"]["applied_filters"]
        self.assertEqual(scope, {"districts": ["Đống Đa"], "room_types": ["studio_mini"], "max_rent_vnd": 5000000})
        expected = [r for r in self.rows if r["district"] == "Đống Đa" and r["room_type"] == "studio_mini" and r["price_basis"] == "room" and r["rent_vnd_month"] <= 5000000]
        self.assertEqual(second["context"]["sample_size"], len(expected))
        independent = self.ask("Giá thuê tại Thanh Xuân", history)
        self.assertEqual(independent["context"]["applied_filters"], {"districts": ["Thanh Xuân"]})
        relaxed = self.ask("Bỏ giới hạn giá", history)
        self.assertNotIn("max_rent_vnd", relaxed["context"]["applied_filters"])
        implicit = self.ask("Giá trung vị là bao nhiêu?", history)
        self.assertEqual(implicit["context"]["applied_filters"], first["context"]["applied_filters"])
        reset = self.ask("Giá trung vị toàn thị trường", history)
        self.assertEqual(reset["context"]["applied_filters"], {})

    @patch("ai.rag_chatbot.generate_with_gemini")
    def test_empty_query_never_calls_gemini_or_model(self, generate):
        analysis = Mock()
        result = ask_rag_assistant("Studio dưới 0.01 triệu ở Cầu Giấy", api_key="test-key",
                                   filtered_df=self.rows, analysis_provider=analysis)
        self.assertEqual(result["status"], "empty")
        self.assertEqual(result["sample_size"], 0)
        self.assertIsNone(result["kpis"]["median_rent"])
        self.assertEqual(result["indexed_count"], 698)
        self.assertTrue(result["sources"])
        generate.assert_not_called()
        analysis.assert_not_called()
        self.assertGreater(result["indexed_count"], len(self.rows))

    @patch("ai.rag_chatbot.generate_with_gemini", return_value=("Câu trả lời thử", None))
    def test_gemini_receives_history_and_scoped_model_results(self, generate):
        model = {"status": "ready", "price_model": {"dataset_size": 230, "random_forest": {"MAE": 123456}}}
        analysis = Mock(return_value=model)
        history = [{"role": "user", "content": "Giá tại Cầu Giấy"},
                   {"role": "assistant", "content": "Đã chọn Cầu Giấy", "context": {"applied_filters": {"districts": ["Cầu Giấy"]}}}]
        result = ask_rag_assistant("Vậy sai số mô hình là bao nhiêu?", filtered_df=self.rows,
                                   history=history, analysis_provider=analysis)
        self.assertEqual(result["provider"], "Gemini")
        self.assertEqual(result["ai_analysis"], model)
        self.assertTrue(all(r["district"] == "Cầu Giấy" for r in analysis.call_args.args[0]))
        prompt = generate.call_args.args[0]
        self.assertIn("Đã chọn Cầu Giấy", prompt)
        self.assertIn("123456", prompt)

    @patch("providers.ai_service.TV3_ML_AVAILABLE", False)
    def test_local_ai_answer_uses_matching_saved_report(self):
        result = self.ask("Những yếu tố nào ảnh hưởng đến giá?")
        self.assertEqual(result["context"]["ai_analysis"]["status"], "precomputed")
        self.assertIn("hoán vị", result["answer"])
        self.assertIn("649", result["answer"])
        clusters = self.ask("Có những phân khúc nào?")
        self.assertIn("K-Means", clusters["answer"])
        self.assertIn("0.2987", clusters["answer"])
        scoped = self.ask("Yếu tố ảnh hưởng đến giá tại Cầu Giấy")
        self.assertIn("Chưa có kết quả", scoped["answer"])


if __name__ == "__main__":
    unittest.main()
