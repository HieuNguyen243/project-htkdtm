"""AI & Machine Learning presentation service connecting TV4 UI directly to TV3 (src/backend/ai)."""

from __future__ import annotations

import json
import hashlib
import sys
from pathlib import Path
from typing import Any

from config import DEFAULT_GEMINI_API_KEY

FRONTEND_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = FRONTEND_DIR.parent / "backend"
TV3_REPORT_PATH = FRONTEND_DIR.parents[1] / "evaluation" / "results" / "tv3_market_report.json"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from ai import (  # type: ignore[import-not-found]
        DataRepository as Tv3DataRepository,
        PriceModel as Tv3PriceModel,
        detect_price_anomalies as tv3_detect_price_anomalies,
        run_market_clustering as tv3_run_market_clustering,
    )

    TV3_ML_AVAILABLE = True
except ImportError:
    Tv3DataRepository = None
    Tv3PriceModel = None
    tv3_detect_price_anomalies = None
    tv3_run_market_clustering = None
    TV3_ML_AVAILABLE = False

# Chat remains available when optional ML packages are absent.
from ai.rag_chatbot import ask_rag_assistant as chat_answer, summarize_slice as chat_summary

# Cache trained TV3 artifacts by dataset signature across Streamlit reruns
_TV3_BUNDLE_CACHE: dict[tuple[int, str], dict[str, Any]] = {}

FEATURE_DISPLAY_LABELS: dict[str, str] = {
    "area_m2": "Diện tích phòng (area_m2)",
    "district": "Vị trí Quận (district)",
    "ward": "Phường / Xã (ward)",
    "room_type": "Loại phòng (room_type)",
    "air_conditioner": "Điều hòa (air_conditioner)",
    "air_conditioner_known": "Khai báo điều hòa",
    "private_bathroom": "Vệ sinh riêng (private_bathroom)",
    "private_bathroom_known": "Khai báo vệ sinh riêng",
    "water_heater": "Bình nóng lạnh (water_heater)",
    "water_heater_known": "Khai báo bình nóng lạnh",
    "washer": "Máy giặt (washer)",
    "washer_known": "Khai báo máy giặt",
    "balcony": "Ban công (balcony)",
    "balcony_known": "Khai báo ban công",
    "kitchen": "Khu bếp (kitchen)",
    "kitchen_known": "Khai báo khu bếp",
    "parking": "Chỗ để xe (parking)",
    "parking_known": "Khai báo chỗ để xe",
    "wifi": "Wi-Fi (wifi)",
    "wifi_known": "Khai báo Wi-Fi",
}

FEATURE_CATEGORIES: dict[str, str] = {
    "area_m2": "Không gian",
    "district": "Vị trí",
    "ward": "Vị trí",
    "room_type": "Loại hình",
}


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    n = len(s)
    return s[n // 2] if n % 2 != 0 else (s[n // 2 - 1] + s[n // 2]) / 2


def _fmt_vnd(amount: float | None) -> str:
    if amount is None:
        return "Chưa có dữ liệu"
    return f"{int(round(amount)):,}".replace(",", ".") + " đ"


def _load_precomputed_tv3_report() -> dict[str, Any]:
    if not TV3_REPORT_PATH.exists():
        return {}
    try:
        return json.loads(TV3_REPORT_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


class MarketAiService:
    """Presentation adapter exposing TV3 ML models, K-Means, Anomaly Detection, and Grounded RAG."""

    MIN_TRAIN_SAMPLES = 15

    def __init__(self, listings: list[dict[str, Any]]) -> None:
        self.listings = listings
        self.room_listings = [
            item for item in listings
            if item.get("price_basis") == "room"
            and item.get("rent_vnd_month") is not None
            and float(item.get("rent_vnd_month") or 0) > 0
        ]
        self.ml_valid_listings = [
            item for item in self.room_listings
            if item.get("area_m2") is not None and float(item.get("area_m2") or 0) > 0
        ]
        self._signature = self._build_signature(self.ml_valid_listings)

    @staticmethod
    def _build_signature(items: list[dict[str, Any]]) -> tuple[int, str]:
        if not items:
            return (0, "empty")
        fields = ("listing_id", "rent_vnd_month", "area_m2", "district", "ward", "room_type",
                  "amenities_json", "fees_json", "quality_flags_json", "duplicate_status")
        records = [{key: item.get(key) for key in fields} for item in items]
        records.sort(key=lambda row: str(row["listing_id"]))
        payload = json.dumps(records, sort_keys=True, ensure_ascii=False, default=str)
        return (len(records), hashlib.sha256(payload.encode("utf-8")).hexdigest())

    def _get_live_bundle(self) -> dict[str, Any] | None:
        """Train (or fetch cached) TV3 PriceModel, anomaly detector, and K-Means bundle."""
        if not TV3_ML_AVAILABLE or len(self.ml_valid_listings) < self.MIN_TRAIN_SAMPLES:
            return None

        cached = _TV3_BUNDLE_CACHE.get(self._signature)
        if cached is not None:
            return cached

        repo = Tv3DataRepository.from_records(self.ml_valid_listings)
        price_model = Tv3PriceModel()
        price_eval = price_model.train_and_evaluate(repository=repo)
        anomalies = tv3_detect_price_anomalies(repository=repo)
        clustering = tv3_run_market_clustering(repository=repo)

        bundle = {
            "price_model": price_model,
            "price_eval": price_eval,
            "anomalies": anomalies,
            "clustering": clustering,
            "is_live_trained": True,
        }
        _TV3_BUNDLE_CACHE[self._signature] = bundle
        return bundle

    def _get_artifact_data(self) -> tuple[dict[str, Any] | None, str]:
        """Return (bundle_dict, status_code: ready | precomputed | insufficient_data)."""
        if len(self.ml_valid_listings) < self.MIN_TRAIN_SAMPLES:
            return None, "insufficient_data"

        live = self._get_live_bundle()
        if live is not None:
            return live, "ready"

        report = _load_precomputed_tv3_report()
        from providers.supabase_provider import SupabaseProvider
        reference = SupabaseProvider(supabase_url="", supabase_anon_key="").get_listings_list()
        reference_service = MarketAiService(reference)
        if report and self._signature == reference_service._signature:
            return {
                "price_model": None,
                "price_eval": report.get("price_model", {}),
                "anomalies": report.get("price_anomalies", {}),
                "clustering": report.get("market_clustering", {}),
                "is_live_trained": False,
            }, "precomputed"

        return None, "model_unavailable"

    def get_model_evaluation_metrics(self) -> dict[str, Any]:
        """Return real RandomForest & K-Means evaluation metrics from TV3."""
        bundle, status = self._get_artifact_data()
        if bundle is None:
            return {
                "status": status,
                "algorithm": "RandomForestRegressor & K-Means (TV3)",
                "sample_size": len(self.room_listings),
                "dataset_size": len(self.ml_valid_listings),
                "mae_vnd": None,
                "mae_formatted": "Không đủ mẫu",
                "rmse_vnd": None,
                "rmse_formatted": "Không đủ mẫu",
                "r2_score": None,
                "r2_percentage": "N/A",
                "baseline_r2": None,
                "r2_delta_pct": None,
                "silhouette_score": None,
                "optimal_clusters": 0,
                "is_live_trained": False,
            }

        price_eval = bundle["price_eval"]
        rf = price_eval.get("random_forest", {})
        base = price_eval.get("baseline", {})
        clust = bundle["clustering"]

        mae = rf.get("MAE")
        rmse = rf.get("RMSE")
        r2 = rf.get("R2")
        base_r2 = base.get("R2", 0.0)
        r2_delta = round((r2 - base_r2) * 100, 1) if r2 is not None and base_r2 is not None else None

        return {
            "status": status,
            "algorithm": f"{price_eval.get('model', 'RandomForestRegressor')} & {clust.get('method', 'KMeans')}",
            "sample_size": len(self.room_listings),
            "dataset_size": price_eval.get("dataset_size", len(self.ml_valid_listings)),
            "train_size": price_eval.get("train_size", 0),
            "test_size": price_eval.get("test_size", 0),
            "mae_vnd": mae,
            "mae_formatted": _fmt_vnd(mae),
            "rmse_vnd": rmse,
            "rmse_formatted": _fmt_vnd(rmse),
            "r2_score": r2,
            "r2_percentage": f"{r2 * 100:.1f}%" if r2 is not None else "N/A",
            "baseline_mae": base.get("MAE"),
            "baseline_r2": base_r2,
            "r2_delta_pct": r2_delta,
            "silhouette_score": clust.get("selected_silhouette"),
            "optimal_clusters": clust.get("selected_k", 0),
            "excluded_area_outliers": clust.get("excluded_area_outliers", 0),
            "is_live_trained": bundle["is_live_trained"],
        }

    def get_feature_importance(self, top_n: int = 7) -> list[dict[str, Any]]:
        """Return normalized permutation feature importance ranking from TV3 PriceModel."""
        bundle, _ = self._get_artifact_data()
        if bundle is None:
            return []

        raw_items = [
            item for item in bundle["price_eval"].get("feature_importance", [])
            if float(item.get("importance") or 0) > 0
        ]
        if not raw_items:
            return []

        top_items = raw_items[:top_n]
        total_imp = sum(float(item["importance"]) for item in top_items) or 1.0
        max_imp = max(float(item["importance"]) for item in top_items) or 1.0

        rows: list[dict[str, Any]] = []
        for item in top_items:
            raw_name = str(item["feature"])
            val = float(item["importance"])
            pct = round(val / total_imp * 100, 1)
            rows.append({
                "raw_feature": raw_name,
                "feature": FEATURE_DISPLAY_LABELS.get(raw_name, raw_name),
                "category": FEATURE_CATEGORIES.get(raw_name, "Tiện nghi"),
                "importance_mae_impact": round(val, 0),
                "weight": min(1.0, val / max_imp),
                "percentage": pct,
            })
        return rows

    def get_market_clusters(self) -> list[dict[str, Any]]:
        """Return K-Means market segments directly from TV3."""
        bundle, _ = self._get_artifact_data()
        if bundle is None:
            return []

        segments = bundle["clustering"].get("segments", [])
        formatted: list[dict[str, Any]] = []
        for seg in segments:
            min_r = _fmt_vnd(seg.get("min_rent"))
            max_r = _fmt_vnd(seg.get("max_rent"))
            med_r = _fmt_vnd(seg.get("median_rent"))
            med_unit = _fmt_vnd(seg.get("median_rent_per_m2"))
            formatted.append({
                "cluster_id": seg.get("cluster_id"),
                "segment_index": seg.get("segment_index"),
                "name": seg.get("segment_name") or f"Cụm {seg.get('cluster_id')}",
                "share_pct": f"{seg.get('share_pct', 0)}%",
                "count": seg.get("listing_count", 0),
                "rent_range": f"{min_r} – {max_r}",
                "median_rent": med_r,
                "median_rent_vnd": seg.get("median_rent", 0),
                "avg_area": f"{seg.get('median_area', 0)} m²",
                "median_rent_per_m2": f"{med_unit}/m²",
                "avg_known_amenities": seg.get("average_known_amenities", 0),
            })
        return formatted

    def _classify_cluster_by_price(self, estimated_rent: float) -> str:
        clusters = self.get_market_clusters()
        if not clusters:
            return "Chưa phân cụm (mẫu nhỏ)"
        nearest = min(
            clusters,
            key=lambda c: abs(float(c.get("median_rent_vnd") or 0) - estimated_rent),
        )
        return str(nearest["name"])

    def estimate_fair_price(
        self,
        area_m2: float,
        district: str,
        room_type: str,
        amenities: dict[str, bool],
    ) -> dict[str, Any]:
        """Estimate reference rent using TV3's trained RandomForestRegressor."""
        area = max(5.0, min(100.0, float(area_m2 or 20.0)))
        bundle, status = self._get_artifact_data()

        price_model = bundle.get("price_model") if bundle else None
        # Nếu lát cắt hiện tại quá nhỏ (<15 tin), nạp mô hình TV3 trên tập chuẩn đầy đủ để vẫn dự báo được
        model_scope = "theo lát cắt hiện tại"
        if price_model is None and TV3_ML_AVAILABLE:
            full_repo = Tv3DataRepository()
            full_valid = full_repo.get_ml_price_data()
            full_sig = (len(full_valid), "tv1_full_default")
            cached_full = _TV3_BUNDLE_CACHE.get(full_sig)
            if cached_full is None:
                pm = Tv3PriceModel()
                pe = pm.train_and_evaluate(repository=full_repo)
                cached_full = {"price_model": pm, "price_eval": pe}
                _TV3_BUNDLE_CACHE[full_sig] = cached_full
            price_model = cached_full["price_model"]
            model_scope = "toàn thị trường TV1 (do lát cắt lọc hiện tại ít mẫu)"

        if price_model is not None:
            pred = price_model.estimate_fair_price({
                "area_m2": area,
                "district": district,
                "room_type": room_type,
                "amenities": amenities,
            })
            fair_price = int(round(float(pred["estimated_rent_vnd_month"])))
            model_name = f"{pred.get('model', 'RandomForestRegressor')} ({model_scope})"
        else:
            # Fallback thống kê trung vị nếu môi trường chưa cài scikit-learn
            pool = [
                float(x["rent_vnd_month"]) for x in self.ml_valid_listings
                if x.get("district") == district and (not room_type or x.get("room_type") == room_type)
            ] or [float(x["rent_vnd_month"]) for x in self.ml_valid_listings]
            fair_price = int(round(_median(pool) or 3_800_000))
            model_name = f"Median Fallback ({status})"

        low_bound = int(round(fair_price * 0.90))
        high_bound = int(round(fair_price * 1.10))

        return {
            "fair_price_vnd": fair_price,
            "fair_price_formatted": _fmt_vnd(fair_price) + "/tháng",
            "low_bound_vnd": low_bound,
            "low_bound_formatted": _fmt_vnd(low_bound) + "/tháng",
            "high_bound_vnd": high_bound,
            "high_bound_formatted": _fmt_vnd(high_bound) + "/tháng",
            "expected_cluster": self._classify_cluster_by_price(fair_price),
            "price_per_m2": int(fair_price / area),
            "price_per_m2_formatted": _fmt_vnd(fair_price / area) + "/m²",
            "model_used": model_name,
        }

    def detect_pricing_outliers(self, top_n: int = 5) -> dict[str, Any]:
        """Return 5-fold cross-validated pricing anomalies from TV3."""
        bundle, _ = self._get_artifact_data()
        if bundle is None:
            return {"bargains": [], "overpriced": [], "bargain_count": 0, "overpriced_count": 0, "thresholds": {"potential_bargain": -0.20, "potential_overpriced": 0.25}}

        raw = bundle["anomalies"]
        items = raw.get("anomalies", [])

        def _format_item(rec: dict[str, Any]) -> dict[str, Any]:
            flags = list(rec.get("quality_warnings") or rec.get("quality_flags") or [])
            return {
                "listing_id": rec.get("listing_id"),
                "title": rec.get("title", ""),
                "district": rec.get("district", ""),
                "ward": rec.get("ward", "") or "Chưa rõ",
                "area_m2": rec.get("area_m2"),
                "actual_rent": rec.get("rent_vnd_month"),
                "predicted_rent": rec.get("predicted_rent"),
                "diff_pct": round(float(rec.get("deviation_rate", 0)) * 100, 1),
                "quality_flags": flags,
            }

        bargains = [_format_item(r) for r in items if r.get("anomaly_type") == "potential_bargain"]
        overpriced = [_format_item(r) for r in items if r.get("anomaly_type") == "potential_overpriced"]
        bargains.sort(key=lambda x: x["diff_pct"])
        overpriced.sort(key=lambda x: x["diff_pct"], reverse=True)

        return {
            "bargains": bargains[:top_n],
            "overpriced": overpriced[:top_n],
            "bargain_count": raw.get("bargain_count", len(bargains)),
            "overpriced_count": raw.get("overpriced_count", len(overpriced)),
            "thresholds": raw.get("thresholds", {"potential_bargain": -0.20, "potential_overpriced": 0.25}),
        }

    def _chat_analysis(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        from providers.supabase_provider import SupabaseProvider
        normalized = SupabaseProvider.from_records(records).get_listings_list()
        if not TV3_ML_AVAILABLE:
            local = SupabaseProvider(supabase_url="", supabase_anon_key="").get_listings_list()
            local_rooms = {r["listing_id"] for r in local if r.get("price_basis") == "room"}
            if {r["listing_id"] for r in normalized} == local_rooms:
                normalized = local
        service = MarketAiService(normalized)
        try:
            bundle, status = service._get_artifact_data()
        except ValueError:
            return {"status": "unavailable", "reason": "Dữ liệu trong phạm vi câu hỏi chưa đủ đa dạng để chạy mô hình."}
        if bundle is None:
            return {"status": status, "reason": "Cần ít nhất 15 tin có giá, diện tích hợp lệ và thư viện AI để phân tích lát cắt này."}
        price = dict(bundle["price_eval"])
        price["feature_importance"] = [
            dict(item, label=FEATURE_DISPLAY_LABELS.get(item["feature"], item["feature"]))
            for item in price.get("feature_importance", []) if item["importance"] > 0
        ][:5]
        outliers = service.detect_pricing_outliers(top_n=3)
        return {
            "status": status, "scope": "Các tin khớp bộ lọc giao diện và điều kiện hội thoại",
            "price_model": price,
            "clustering": {key: value for key, value in bundle["clustering"].items() if key != "evaluations"},
            "anomalies": {
                "bargain_count": outliers["bargain_count"],
                "overpriced_count": outliers["overpriced_count"],
                "thresholds": outliers["thresholds"],
                "examples": outliers["bargains"] + outliers["overpriced"],
            },
        }

    def ask_rag_assistant(
        self,
        query: str,
        filtered_listings: list[dict[str, Any]],
        gemini_api_key: str | None = None,
        history: list[dict[str, Any]] | None = None,
        ui_context: dict[str, Any] | None = None,
        gemini_model: str | None = None,
    ) -> dict[str, Any]:
        key = DEFAULT_GEMINI_API_KEY if gemini_api_key is None else gemini_api_key
        res = chat_answer(question=query, api_key=key, history=history,
                          filtered_df=self.listings, analysis_provider=self._chat_analysis,
                          ui_context=ui_context, model_name=gemini_model)
        kpis = res["kpis"]
        return {
            "answer": res["answer"], "status": res["status"],
            "engine": "Gemini" if res["provider"] == "Gemini" else "Số liệu cục bộ" if res["provider"] != "local_policy" else None,
            "fallback_reason": res.get("fallback_reason"),
            "context": {
                "sample_size": res["sample_size"],
                "median_rent": kpis.get("median_rent"),
                "avg_rent": kpis.get("average_rent"),
                "min_rent": kpis.get("min_rent"), "max_rent": kpis.get("max_rent"),
                "representative_listings": res["sources"],
                "applied_filters": res["applied_filters"], "intent": res["intent"],
                "ai_analysis": res["ai_analysis"],
                "indexed_count": res["indexed_count"],
                "retrieval_method": res["retrieval_method"],
            } if res["sample_size"] or res["sources"] else None,
        }

    def summarize_slice(
        self,
        filtered_listings: list[dict[str, Any]],
        gemini_api_key: str | None = None,
    ) -> str:
        key = DEFAULT_GEMINI_API_KEY if gemini_api_key is None else gemini_api_key
        room_subset = [x for x in filtered_listings if x.get("price_basis") == "room"] or filtered_listings
        res = chat_summary(room_subset, api_key=key)
        summary = res["summary"]
        body = summary if isinstance(summary, str) else "\n".join(f"- {line}" for line in summary)
        return f"### Tóm tắt dữ liệu đang chọn\n{body}"
