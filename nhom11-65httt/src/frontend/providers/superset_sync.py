"""Superset authentication, dashboard validation and batch-scoped embedding tokens."""
from __future__ import annotations

import json
import re
import time
from urllib.parse import urlparse

import requests
from config import service_setting
from providers.market_report import ReportError

from bi.superset.dashboard_contract import DASHBOARD_SLUG, DASHBOARD_VIEWS, AUDIT_VIEW

REQUIRED_COLUMNS = {"listing_id", "district", "room_type", "source_name", "price_basis", "rent_vnd_month", "area_m2"}
SAFE_COLUMNS = REQUIRED_COLUMNS | {"batch_id", "dataset_version", "data_origin"}


class SyncError(ReportError):
    pass


def sync_configured():
    return bool(service_setting("SUPERSET_ACCESS_TOKEN") or
                (service_setting("SUPERSET_USERNAME") and service_setting("SUPERSET_PASSWORD")))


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
        token = service_setting("SUPERSET_ACCESS_TOKEN")
        if not token:
            if not sync_configured():
                raise SyncError("Thiết lập SUPERSET_USERNAME và SUPERSET_PASSWORD hoặc SUPERSET_ACCESS_TOKEN trên máy chủ giao diện để bật đồng bộ.")
            token = self._request("POST", "/security/login", json={
                "username": service_setting("SUPERSET_USERNAME"), "password": service_setting("SUPERSET_PASSWORD"),
                "provider": "db", "refresh": True,
            }).get("access_token")
        if not token:
            raise SyncError("Superset chưa cấp access token cho kết nối đồng bộ.")
        self.session.headers.update({"Authorization": f"Bearer {token}", "Referer": self.base_url + "/"})
        csrf = self._request("GET", "/security/csrf_token/").get("result")
        if csrf:
            self.session.headers["X-CSRFToken"] = csrf
        self._authenticated_at = time.time()

    def refresh(self, slug: str, batch_id: str) -> None:
        self._bundles.pop((slug, batch_id), None)

    def prepare(self, slug: str, batch_id: str) -> dict:
        if slug != DASHBOARD_SLUG:
            raise SyncError("Website sử dụng dashboard tổng hợp phongtro-market.")
        if not isinstance(batch_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", batch_id):
            raise SyncError("Mã đợt dữ liệu không hợp lệ.")
        self.authenticate()
        cache_key = (slug, batch_id)
        cached = self._bundles.get(cache_key)
        if cached and cached["expires_at"] > time.time() + 60:
            return cached
        try:
            dashboard = self._request("GET", f"/dashboard/{slug}")["result"]
            embedded = self._request("GET", f"/dashboard/{slug}/embedded")["result"]
            charts = self._request("GET", f"/dashboard/{slug}/charts")["result"]
            datasets, anchors = {}, {}
            for chart in charts:
                form = chart.get("form_data") or chart.get("params") or {}
                form = json.loads(form) if isinstance(form, str) else form
                dataset_id = int(str(form["datasource"]).split("__")[0])
                if dataset_id not in datasets:
                    dataset = self._request("GET", f"/dataset/{dataset_id}")["result"]
                    view = dataset.get("table_name")
                    if dataset.get("schema") != "analytics" or view not in DASHBOARD_VIEWS:
                        raise SyncError("Nguồn dữ liệu dashboard không khớp bốn view phân tích theo đợt.")
                    available = {column["column_name"] for column in dataset["columns"]}
                    required = ({"total_rows", "accepted_rows", "rejected_rows"}
                                if view == AUDIT_VIEW else REQUIRED_COLUMNS)
                    if not (required | {"batch_id", "data_origin"}) <= available:
                        raise SyncError(f"Dataset {view} thiếu batch_id hoặc cột dữ liệu cần thiết.")
                    datasets[dataset_id] = {"view": view, "columns": available}
                view = datasets[dataset_id]["view"]
                predicates = form.get("adhoc_filters", [])
                simple = {f.get("subject"): f for f in predicates
                          if f.get("expressionType") == "SIMPLE" and f.get("clause") == "WHERE"}
                fixed = {"data_origin": ["real"]}
                if view in DASHBOARD_VIEWS[:2]:
                    fixed["price_basis"] = ["room"]
                if any(simple.get(col, {}).get("operator") != "IN"
                       or simple[col].get("comparator") != value for col, value in fixed.items()):
                    raise SyncError("Biểu đồ thiếu điều kiện dữ liệu thật hoặc cơ sở giá theo phòng.")
                if "batch_id" in simple:
                    raise SyncError("Bỏ điều kiện batch_id cố định trên chart để website chọn đợt qua guest token.")
                metric = form.get("metric") or {}
                if (view != AUDIT_VIEW and form.get("viz_type") == "big_number_total"
                        and isinstance(metric, dict)
                        and "".join(metric.get("sqlExpression", "").upper().split()) == "COUNT(DISTINCTLISTING_ID)"
                        and set(simple) <= set(fixed) and len(predicates) == len(fixed)):
                    anchors[view] = chart["id"]
            views = {item["view"] for item in datasets.values()}
            if views != set(DASHBOARD_VIEWS) or set(anchors) != set(DASHBOARD_VIEWS[:3]):
                raise SyncError("Dashboard tổng hợp cần đủ bốn dataset và biểu đồ tổng số tin của ba góc phân tích.")
            token = self._request("POST", "/security/guest_token/", json={
                "user": {"username": "market-report-reader", "first_name": "Market", "last_name": "Report"},
                "resources": [{"type": "dashboard", "id": embedded["uuid"]}],
                "rls": [{"clause": f"batch_id = '{batch_id}' AND data_origin = 'real'"}],
            }).get("token")
            if not token:
                raise SyncError("Superset chưa cấp guest token cho dashboard.")
            primary_id = next(identifier for identifier, item in datasets.items() if item["view"] == DASHBOARD_VIEWS[0])
            bundle = {
                "slug": slug, "dashboard_id": dashboard["id"], "embedded_id": embedded["uuid"],
                "dataset_id": primary_id, "anchor_id": anchors[DASHBOARD_VIEWS[0]],
                "dataset_ids": {item["view"]: identifier for identifier, item in datasets.items()},
                "anchor_ids": anchors, "columns": sorted(datasets[primary_id]["columns"] & SAFE_COLUMNS),
                "guest_token": token, "expires_at": time.time() + 240, "batch_id": batch_id,
            }
            self._bundles[cache_key] = bundle
            return bundle
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise SyncError("Cấu hình dashboard Superset chưa đầy đủ. Kiểm tra Embed và bốn dataset theo đợt.") from None
