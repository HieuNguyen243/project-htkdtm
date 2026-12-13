"""Superset SDK authentication and queries against the dashboard's own dataset.

The first, unqualified listing-count chart defines the population being analysed.
Native filters are validated against dashboard metadata. Unknown semantics fail
closed instead of silently falling back to a different local dataset.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
import hashlib
import json
import os
import re
import time
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests

from providers.market_report import ReportError, build_report_context
from ai.periodic_data import temporal_query_context, NOTICE

PRIMARY_VIEWS = {
    "phongtro-market": "vw_market_price",
    "phongtro-affordability": "vw_affordability",
    "phongtro-quality": "vw_listing_quality",
}
SAFE_COLUMNS = {
    "listing_id", "batch_id", "dataset_version", "data_origin", "source_name", "district", "ward",
    "room_type", "price_basis", "rent_vnd_month", "area_m2", "collected_at", "posted_at", "posted_date",
    "fees_json", "geo_confidence", "duplicate_status", "quality_flags_json", "missing_fee_info",
    "missing_price", "missing_area", "suspected_duplicate",
}
MAX_ROWS = 10_000


def primary_view(slug, batch_id=None):
    if slug in PRIMARY_VIEWS:
        return PRIMARY_VIEWS[slug].replace("vw_", "vw_batch_", 1) if batch_id else PRIMARY_VIEWS[slug]
    if re.fullmatch(r"demo-(market|affordability|quality)-(week_\d{8}|month_\d{6})", slug):
        return "vw_periodic_demo"
    raise SyncError("Dashboard chưa được cấu hình đồng bộ.")


SAFE_COLUMNS.update({"period_id", "period_kind", "period_label", "scenario_id", "snapshot_at", "is_partial"})


class SyncError(ReportError):
    pass


def sync_configured() -> bool:
    return bool(os.getenv("SUPERSET_ACCESS_TOKEN") or
                (os.getenv("SUPERSET_USERNAME") and os.getenv("SUPERSET_PASSWORD")))


def effective_mask(mask: dict) -> dict:
    """Canonicalize applied predicates; discard UI labels and change flags."""
    if not isinstance(mask, dict) or len(mask) > 100:
        raise SyncError("Sự kiện bộ lọc Superset không hợp lệ.")
    result = {}
    for key, item in mask.items():
        if key in {"nativeFiltersChanged", "crossFiltersChanged"}:
            continue
        if not isinstance(item, dict):
            raise SyncError("Trạng thái bộ lọc Superset không hợp lệ.")
        extra = item.get("extraFormData") or {}
        if not isinstance(extra, dict):
            raise SyncError("Điều kiện lọc Superset không hợp lệ.")
        extra = {k: v for k, v in extra.items() if v is not None and v != [] and v != {} and v != ""}
        if extra:
            result[str(key)] = extra
    if len(json.dumps(result, ensure_ascii=False)) > 32_000:
        raise SyncError("Bộ lọc Superset vượt quá kích thước hỗ trợ.")
    return result


def event_signature(mask: dict) -> str:
    return hashlib.sha256(json.dumps(effective_mask(mask), sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def query_for_mask(bundle: dict, mask: dict, columns: list[str]) -> tuple[dict, dict]:
    """Apply the current dashboards' native select filters, including AND semantics.

    Scoped filters that do not affect the reference chart are rejected explicitly.
    The data query uses the same default WHERE predicates and the same guest RLS.
    """
    form = bundle["anchor_form"]
    filters = []
    for item in form.get("adhoc_filters", []):
        if item.get("expressionType") != "SIMPLE" or item.get("clause") != "WHERE":
            raise SyncError("Báo cáo có điều kiện SQL tùy chỉnh chưa hỗ trợ đồng bộ nhận định.")
        filters.append({"col": item["subject"], "op": item["operator"], "val": item.get("comparator")})
    labels = {}
    if bundle.get("batch_id"):
        filters.append({"col": "batch_id", "op": "IN", "val": [bundle["batch_id"]]})
        labels["Đợt thu thập"] = [{"col": "batch_id", "op": "IN", "val": [bundle["batch_id"]]}]
    configs = {f["id"]: f for f in bundle["native_filters"]}
    for filter_id, extra in effective_mask(mask).items():
        config = configs.get(filter_id)
        if not config or config.get("filterType") != "filter_select":
            raise SyncError("Bộ lọc này chưa hỗ trợ đồng bộ. Nhận định tự động đã tạm dừng để tránh phân tích sai phạm vi.")
        scope = config.get("scope") or {}
        if (scope.get("rootPath", ["ROOT_ID"]) != ["ROOT_ID"] or
                bundle["anchor_id"] in scope.get("excluded", [])):
            raise SyncError("Bộ lọc có phạm vi biểu đồ riêng chưa hỗ trợ cho nhận định tổng hợp.")
        if set(extra) - {"filters"}:
            raise SyncError("Điều kiện lọc mở rộng chưa hỗ trợ đồng bộ tự động.")
        target_columns = {t.get("column", {}).get("name") for t in config.get("targets", [])}
        for item in extra.get("filters", []):
            if (not isinstance(item, dict) or set(item) - {"col", "op", "val"} or
                    item.get("col") not in target_columns or item.get("col") not in columns or
                    item.get("op") not in {"IN", "NOT IN", "IS NULL", "IS NOT NULL"}):
                raise SyncError("Không thể ánh xạ chính xác điều kiện lọc Superset sang dữ liệu báo cáo.")
            value = item.get("val")
            if item["op"] in {"IN", "NOT IN"} and (not isinstance(value, list) or len(value) > 200 or
                    not all(isinstance(v, (str, int, float, bool)) or v is None for v in value)):
                raise SyncError("Giá trị bộ lọc Superset không hợp lệ.")
            filters.append(deepcopy(item))
        labels[config.get("name") or filter_id] = extra.get("filters", [])
    query = {
        "datasource": {"id": bundle["dataset_id"], "type": "table"},
        "force": False, "result_format": "json", "result_type": "full",
        "form_data": {"dashboardId": bundle["dashboard_id"], "slice_id": bundle["anchor_id"]},
        "queries": [{"columns": columns, "metrics": [], "filters": filters,
                     "time_range": form.get("time_range", "No filter"), "row_limit": MAX_ROWS,
                     "orderby": [["listing_id", True]]}],
    }
    return query, labels


class SupersetSyncClient:
    def __init__(self, base_url: str):
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise SyncError("Địa chỉ Superset không hợp lệ.")
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self._authenticated_at = 0.0
        self._bundles = {}

    def _request(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = self.session.request(method, self.base_url + "/api/v1" + path,
                                            timeout=20, allow_redirects=False, **kwargs)
            if response.status_code >= 300:
                raise SyncError(f"Superset API phản hồi HTTP {response.status_code}. Kiểm tra kết nối và quyền truy cập dashboard/guest token.")
            body = response.json()
            if not isinstance(body, dict):
                raise ValueError("Invalid API response")
            return body
        except (requests.RequestException, ValueError):
            raise SyncError("Không lấy được dữ liệu đồng bộ từ Superset. Vui lòng thử lại kết nối.") from None

    def authenticate(self) -> None:
        if time.time() - self._authenticated_at < 240:
            return
        token = os.getenv("SUPERSET_ACCESS_TOKEN", "")
        if not token:
            if not sync_configured():
                raise SyncError("Thiết lập SUPERSET_USERNAME và SUPERSET_PASSWORD hoặc SUPERSET_ACCESS_TOKEN trên máy chủ giao diện để bật đồng bộ.")
            token = self._request("POST", "/security/login", json={
                "username": os.environ["SUPERSET_USERNAME"], "password": os.environ["SUPERSET_PASSWORD"],
                "provider": "db", "refresh": True,
            }).get("access_token")
        if not token:
            raise SyncError("Superset chưa cấp access token cho kết nối đồng bộ.")
        self.session.headers.update({"Authorization": f"Bearer {token}", "Referer": self.base_url + "/"})
        csrf = self._request("GET", "/security/csrf_token/").get("result")
        if csrf:
            self.session.headers["X-CSRFToken"] = csrf
        self._authenticated_at = time.time()

    def prepare(self, slug: str, batch_id: str | None = None) -> dict:
        if batch_id and not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", batch_id):
            raise SyncError("Mã đợt dữ liệu không hợp lệ.")
        view = primary_view(slug, batch_id)
        self.authenticate()
        cache_key = (slug, batch_id) if batch_id else slug
        cached = self._bundles.get(cache_key)
        if cached and cached["expires_at"] > time.time() + 60:
            return cached
        try:
            dashboard = self._request("GET", f"/dashboard/{slug}")["result"]
            embedded = self._request("GET", f"/dashboard/{slug}/embedded")["result"]
            charts = self._request("GET", f"/dashboard/{slug}/charts")["result"]
            metadata = dashboard.get("json_metadata") or {}
            metadata = json.loads(metadata) if isinstance(metadata, str) else metadata
            anchor = None
            for chart in charts:
                form = chart.get("form_data") or chart.get("params") or {}
                form = json.loads(form) if isinstance(form, str) else form
                metric = form.get("metric") or {}
                subjects = {f.get("subject") for f in form.get("adhoc_filters", [])}
                if (form.get("viz_type") == "big_number_total" and isinstance(metric, dict) and
                        metric.get("sqlExpression", "").upper().replace(" ", "") == "COUNT(DISTINCTLISTING_ID)" and
                        subjects <= ({"data_origin", "price_basis", "scenario_id", "period_id"} if view == "vw_periodic_demo" else {"data_origin", "price_basis"})):
                    anchor = chart, form
                    break
            if not anchor:
                raise SyncError("Không tìm thấy biểu đồ tổng số tin để xác định phạm vi dữ liệu của dashboard.")
            chart, form = anchor
            if view == "vw_periodic_demo":
                predicates = {item.get("subject"): item.get("comparator") for item in form.get("adhoc_filters", [])}
                if predicates.get("period_id") != [slug.rsplit("-", 1)[-1]] or not predicates.get("scenario_id"):
                    raise SyncError("Dashboard mô phỏng phải khóa đúng kỳ và kịch bản đã chọn.")
            dataset_id = int(str(form["datasource"]).split("__")[0])
            dataset = self._request("GET", f"/dataset/{dataset_id}")["result"]
            if dataset.get("table_name") != view or dataset.get("schema") != "analytics":
                raise SyncError("Nguồn dữ liệu dashboard không khớp view phân tích được hỗ trợ.")
            columns = sorted({c["column_name"] for c in dataset["columns"]} & SAFE_COLUMNS)
            if batch_id and "batch_id" not in columns:
                raise SyncError("Dataset Superset thiếu batch_id; không thể bảo đảm báo cáo đúng đợt.")
            if not {"listing_id", "district", "room_type", "source_name", "price_basis", "rent_vnd_month", "area_m2"} <= set(columns):
                raise SyncError("Dataset Superset thiếu cột cần thiết cho nhận định thị trường.")
            native_filters = metadata.get("native_filter_configuration", [])
            bundle = {"slug": slug, "dashboard_id": dashboard["id"], "embedded_id": embedded["uuid"],
                      "view": view,
                      "anchor_id": chart["id"], "anchor_form": form, "dataset_id": dataset_id,
                      "columns": columns, "native_filters": native_filters,
                      "unfiltered_charts": [c.get("slice_name", str(c["id"])) for c in charts
                                             if c["id"] in {x for f in native_filters for x in f.get("scope", {}).get("excluded", [])}]}
            token = self._request("POST", "/security/guest_token/", json={
                "user": {"username": "market-report-reader", "first_name": "Market", "last_name": "Report"},
                "resources": [{"type": "dashboard", "id": embedded["uuid"]}],
                "rls": [{"clause": f"batch_id = '{batch_id}' AND data_origin = 'real'"}] if batch_id else [],
            }).get("token")
            if not token:
                raise SyncError("Superset chưa cấp guest token cho dashboard.")
            bundle.update(guest_token=token, expires_at=time.time() + 240)
            if batch_id:
                bundle["batch_id"] = batch_id
            self._bundles[cache_key] = bundle
            return bundle
        except (KeyError, TypeError, ValueError, AttributeError):
            raise SyncError("Cấu hình dashboard Superset chưa đầy đủ để đồng bộ. Kiểm tra chế độ Embed và quyền đọc dataset.") from None

    def refresh(self, slug: str, batch_id: str | None = None) -> None:
        self._bundles.pop((slug, batch_id) if batch_id else slug, None)

    def filtered_context(self, bundle: dict, mask: dict, report_title: str) -> dict:
        payload, labels = query_for_mask(bundle, mask, bundle["columns"])
        # Use the same guest identity as the iframe, never the service account's
        # broader data access. Avoid sending server credentials to the browser.
        try:
            guest = requests.Session()
            guest.headers["X-GuestToken"] = bundle["guest_token"]
            csrf_response = guest.get(self.base_url + "/api/v1/security/csrf_token/", timeout=15, allow_redirects=False)
            if csrf_response.status_code == 200:
                csrf = csrf_response.json().get("result")
                if csrf:
                    guest.headers["X-CSRFToken"] = csrf
            response = guest.post(self.base_url + "/api/v1/chart/data", json=payload,
                                  timeout=30, allow_redirects=False)
            if response.status_code != 200:
                raise SyncError(f"Không truy vấn được dữ liệu theo quyền dashboard (HTTP {response.status_code}). Nhận định tự động đã tạm dừng.")
            result = response.json()["result"][0]
            if result.get("error") or result.get("status") == "failed":
                raise SyncError("Superset chưa truy vấn được dữ liệu theo bộ lọc. Vui lòng thử lại.")
            rows = result["data"]
            if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
                raise ValueError("Invalid records")
            if bundle.get("batch_id") and any(row.get("batch_id") != bundle["batch_id"] for row in rows):
                raise SyncError("Superset trả dữ liệu khác đợt đang chọn. Nhận định tự động đã tạm dừng.")
            if len(rows) >= MAX_ROWS:
                raise SyncError("Phạm vi đạt giới hạn 10.000 tin. Hãy thu hẹp bộ lọc để nhận định không bị thiếu dữ liệu.")
            for row in rows:
                stamp = row.get("collected_at")
                if isinstance(stamp, (int, float)):
                    row["collected_at"] = datetime.fromtimestamp(stamp / 1000, ZoneInfo("Asia/Bangkok")).isoformat()
            view = bundle.get("view") or primary_view(bundle["slug"], bundle.get("batch_id"))
            context = build_report_context(rows, report_title, labels, f"Superset · analytics.{view}")
            if view == "vw_periodic_demo":
                context.update(data_origin="synthetic", simulation_notice=NOTICE)
                if rows:
                    history_query = deepcopy(payload)
                    history_filters = history_query["queries"][0]["filters"]
                    period_id = next(predicate["val"][0] for predicate in history_filters if predicate["col"] == "period_id")
                    cutoff = rows[0]["snapshot_at"]
                    if isinstance(cutoff, (int, float)):
                        cutoff = datetime.fromtimestamp(cutoff / 1000, ZoneInfo("Asia/Bangkok")).isoformat()
                    history_query["queries"][0]["filters"] = [predicate for predicate in history_filters if predicate["col"] != "period_id"] + [
                        {"col": "period_kind", "op": "IN", "val": [period_id.split("_", 1)[0]]},
                        {"col": "snapshot_at", "op": "<=", "val": cutoff},
                    ]
                    comparison_response = guest.post(self.base_url + "/api/v1/chart/data", json=history_query, timeout=30, allow_redirects=False)
                    if comparison_response.status_code != 200:
                        raise SyncError("Chưa truy vấn được lịch sử các kỳ theo quyền dashboard. Nhận định đã tạm dừng.")
                    history_result = comparison_response.json()["result"][0]
                    if history_result.get("error") or history_result.get("status") == "failed":
                        raise SyncError("Superset chưa trả về đầy đủ số liệu so sánh các kỳ.")
                    comparison_rows = history_result["data"]
                    if len(comparison_rows) >= MAX_ROWS:
                        raise SyncError("Lịch sử mô phỏng vượt giới hạn truy vấn. Hãy thu hẹp bộ lọc.")
                    for row in comparison_rows:
                        stamp = row.get("snapshot_at")
                        if isinstance(stamp, (int, float)):
                            row["snapshot_at"] = datetime.fromtimestamp(stamp / 1000, ZoneInfo("Asia/Bangkok")).isoformat()
                    context.update(temporal_query_context(comparison_rows, period_id))
            context["scope_origin"] = "superset"
            context["dashboard_slug"] = bundle["slug"]
            context["default_predicates"] = payload["queries"][0]["filters"]
            context["unfiltered_charts"] = bundle["unfiltered_charts"]
            context["dataset_versions"] = sorted({str(row["dataset_version"]) for row in rows if row.get("dataset_version")})
            # A view not exposing a field cannot establish its missingness.
            available = set(bundle["columns"])
            quality = context["quality"]
            for field, indicator in (("missing_price_count", "missing_price"), ("missing_area_count", "missing_area")):
                if indicator in available:
                    quality[field] = sum(r.get(indicator) == 1 for r in rows)
            if "missing_fee_info" in available:
                quality["missing_fees_count"] = sum(r.get("missing_fee_info") == 1 for r in rows)
            elif "fees_json" not in available:
                quality["missing_fees_count"] = None
            if not {"posted_at", "posted_date"} & available:
                quality["missing_posted_date_count"] = None
            if not {"duplicate_status", "quality_flags_json"} & available:
                quality["possible_duplicate_count"] = None
            if "geo_confidence" not in available:
                quality["area_only_or_unknown_location_count"] = None
            context["limitations"].append("Chỉ nhận định trên view dữ liệu tin đăng của dashboard; các biểu đồ nhật ký batch bị loại khỏi phạm vi bộ lọc vẫn giữ phạm vi riêng. Chỉ số null là chưa có trường dữ liệu để tính.")
            return context
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError, StopIteration):
            raise SyncError("Không nhận được dữ liệu hoàn chỉnh từ Superset. Không dùng CSV thay thế cho phạm vi đã đồng bộ.") from None
