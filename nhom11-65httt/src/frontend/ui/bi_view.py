"""Superset dashboards followed by auditable, on-demand Gemini commentary."""
from __future__ import annotations

from datetime import datetime
import json
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

from config import DEFAULT_GEMINI_MODEL, DEFAULT_SUPERSET_URL, PRICE_BASIS_LABELS, ROOM_TYPES, SUPERSET_DASHBOARDS
from providers.market_report import REPORT_SECTIONS, ReportError, build_report_context, generate_market_commentary, report_fingerprint
from providers.supabase_provider import SupabaseProvider
from providers.superset_sync import SupersetSyncClient, SyncError, effective_mask, event_signature, sync_configured
from components.superset_bridge import render_superset_bridge
from ai.periodic_data import temporal_context, NOTICE
from ui.components import check_superset_health, is_safe_http_url


@st.cache_data(ttl=30, show_spinner=False)
def superset_available(base_url: str) -> bool:
    return check_superset_health(base_url, timeout=2)


def _sync_instance(base_url: str, slug: str, batch_id: str | None = None) -> str:
    identity = (base_url, slug, batch_id)
    if st.session_state.get("superset_active_identity") != identity:
        st.session_state["superset_active_identity"] = identity
        st.session_state["superset_instance_counter"] = st.session_state.get("superset_instance_counter", 0) + 1
    return str(st.session_state["superset_instance_counter"])


def _render_synced_embed(base_url: str, dashboard: dict[str, str], instance: str, state: dict, batch_id: str | None = None) -> dict | None:
    clients = st.session_state.setdefault("superset_sync_clients", {})
    state["embed_rendered"] = False
    try:
        client = clients.setdefault(base_url, SupersetSyncClient(base_url))
        bundle = client.prepare(dashboard["slug"], batch_id) if batch_id else client.prepare(dashboard["slug"])
        state["embed_rendered"] = True
        event = render_superset_bridge(base_url, bundle, instance)
        if isinstance(event, dict) and event.get("slug") == dashboard["slug"] and event.get("instance") == instance:
            if event.get("type") == "refresh_token" and state.get("refreshed_revision") != event.get("revision"):
                state["refreshed_revision"] = event.get("revision")
                client.refresh(dashboard["slug"], batch_id) if batch_id else client.refresh(dashboard["slug"])
                st.rerun()
            if event.get("type") == "filters_changed":
                mask = event.get("data_mask")
                effective_mask(mask)
                state.update(used=True, mask=mask, signature=event_signature(mask), bridge_error=None)
            elif event.get("type") == "bridge_error":
                state["bridge_error"] = "Kết nối sự kiện bộ lọc Superset bị gián đoạn. Vui lòng tải lại dashboard."
        if state.get("used"):
            return {"state": state, "client": client, "bundle": bundle}
        if state.get("bridge_error"):
            st.warning(state["bridge_error"])
        else:
            st.caption("Chưa áp dụng bộ lọc Superset: có thể dùng bộ lọc riêng ở phần nhận định. Sau lần lọc đầu tiên, nhận định tự động theo Superset, kể cả khi xóa bộ lọc.")
    except SyncError as exc:
        st.warning(str(exc))
        if state.get("used"):
            return {"state": state, "error": str(exc)}
    return None


def _render_dashboard(base_url: str, dashboard: dict[str, str], batch_id: str | None = None) -> dict | None:
    instance = _sync_instance(base_url, dashboard["slug"], batch_id)
    state = st.session_state.setdefault("superset_sync_states", {}).setdefault(instance, {})
    with st.container(border=True, key="report_dashboard"):
        heading, action = st.columns([4, 1], vertical_alignment="center")
        with heading:
            st.subheader(dashboard["title"])
            st.caption(dashboard["description"])
        valid_url = is_safe_http_url(base_url)
        url = f"{base_url.rstrip('/')}/superset/dashboard/{dashboard['slug']}/" if valid_url else ""
        with action:
            if valid_url and not batch_id:
                st.link_button("Mở toàn màn hình", url, width="stretch", icon=":material/open_in_new:")
        if not valid_url:
            st.warning("Địa chỉ Superset chưa hợp lệ. Mở Cấu hình dịch vụ để nhập địa chỉ HTTP hoặc HTTPS.")
            return

        online = superset_available(base_url)
        force_embed = False
        if not online:
            st.html('''<div class="report-offline"><span class="report-offline-icon">▥</span>
                <h3>Chưa kết nối được máy chủ báo cáo</h3>
                <p>Dashboard sẽ hiển thị tại đây khi Apache Superset sẵn sàng.</p></div>''')
            retry, _ = st.columns([1, 3])
            if retry.button("Kiểm tra lại kết nối", icon=":material/refresh:", width="stretch"):
                superset_available.clear()
                st.rerun()
            with st.expander("Hỗ trợ kết nối báo cáo"):
                st.write("Kiểm tra địa chỉ Superset trong Cấu hình dịch vụ. Nếu cần đăng nhập, hãy mở báo cáo toàn màn hình và đăng nhập trước.")
                st.caption("Máy chủ Superset cần cho phép nhúng từ địa chỉ của cổng báo cáo. Kiểm tra kết nối phía máy chủ không xác nhận được quyền xem dashboard.")
                force_embed = st.checkbox("Thử nhúng trực tiếp trong trình duyệt", key="report_force_embed")
        if online or force_embed:
            if sync_configured():
                sync = _render_synced_embed(base_url, dashboard, instance, state, batch_id)
                if sync is not None:
                    return sync
                if not state.get("embed_rendered"):
                    if batch_id:
                        st.info("Cần kết nối Superset Embedded để hiển thị biểu đồ đúng đợt đang chọn.")
                    else:
                        components.iframe(url + "?standalone=1", height=820, scrolling=True)
            else:
                if batch_id:
                    st.info("Thiết lập tài khoản dịch vụ Superset Embedded để biểu đồ được giới hạn đúng đợt đang chọn ở sidebar.")
                else:
                    components.iframe(url + "?standalone=1", height=820, scrolling=True)
            with st.expander("Dashboard trống hoặc yêu cầu đăng nhập?"):
                st.write("Mở toàn màn hình để xác nhận quyền truy cập. Nếu báo cáo vẫn không nhúng được, kiểm tra cấu hình cho phép nhúng trên máy chủ Superset.")
        if state.get("used"):
            return {"state": state, "error": "Kết nối Superset đã gián đoạn. Nhận định tự động tạm dừng; không chuyển sang dữ liệu cục bộ."}
    return None


def _synced_context(sync: dict, dashboard: dict) -> dict | None:
    state = sync["state"]
    error = sync.get("error") or state.get("bridge_error")
    if error:
        st.error(error)
        return None
    if state.get("query_signature") != state["signature"]:
        state["query_signature"] = state["signature"]
        state.pop("context", None)
        state.pop("query_error", None)
        try:
            with st.spinner("Đang lấy dữ liệu theo bộ lọc Superset…"):
                state["context"] = sync["client"].filtered_context(sync["bundle"], state["mask"], dashboard["title"])
        except SyncError as exc:
            state["query_error"] = str(exc)
    if state.get("query_error"):
        st.error(state["query_error"])
        if st.button("Thử đồng bộ lại", key="retry_superset_data"):
            state.pop("query_signature", None)
            st.rerun()
        return None
    return state.get("context")


def _scope_controls(rows: list[dict]) -> tuple[list[dict], dict[str, str]]:
    with st.expander("Chọn phạm vi nhận định", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        district = c1.selectbox("Khu vực", ["Tất cả"] + sorted({r["district"] for r in rows if r.get("district")}), key="report_district")
        room_type = c2.selectbox("Loại phòng", ["Tất cả"] + sorted({r["room_type"] for r in rows if r.get("room_type")}),
                                format_func=lambda v: ROOM_TYPES.get(v, v), key="report_room_type")
        source = c3.selectbox("Nguồn thu thập", ["Tất cả"] + sorted({r["source_name"] for r in rows if r.get("source_name")}), key="report_source")
        basis = c4.selectbox("Cơ sở giá", ["room", "person", "Tất cả"],
                            format_func=lambda v: PRICE_BASIS_LABELS.get(v, v), key="report_basis")
    filters = {"district": district, "room_type": room_type, "source_name": source, "price_basis": basis}
    selected = [r for r in rows if all(v == "Tất cả" or r.get(k) == v for k, v in filters.items())]
    return selected, filters


def _export_report(result: dict, context: dict, created_at: str, model: str) -> str:
    lines = [f"# {context['report']}", f"Tạo lúc: {created_at} · Mô hình: {model}",
             f"Nguồn: {context['source']} · Số tin: {context['sample_size']}",
             "Phạm vi: " + json.dumps(context["filters"], ensure_ascii=False), "", result["summary"]]
    for section, label in REPORT_SECTIONS.items():
        lines.extend(["", f"## {label}", *[f"- {item}" for item in result[section]]])
    lines.extend(["", "## Số liệu đối chiếu", "```json", json.dumps(context, ensure_ascii=False, indent=2), "```"])
    return "\n".join(lines)


def _superset_scope_text(filters: dict) -> list[str]:
    descriptions = []
    for name, predicates in filters.items():
        parts = []
        for item in predicates:
            values = item.get("val") or []
            text = ", ".join(ROOM_TYPES.get(v, str(v)) if item["col"] == "room_type" else str(v) for v in values)
            if item["op"] == "NOT IN":
                text = "không gồm " + text
            elif item["op"] == "IS NULL":
                text = "chưa có thông tin"
            elif item["op"] == "IS NOT NULL":
                text = "đã có thông tin"
            parts.append(text)
        descriptions.append(f"{name}: " + "; ".join(parts))
    return descriptions or ["Toàn bộ dữ liệu trong phạm vi mặc định của dashboard"]


def _render_commentary(rows: list[dict], dashboard: dict[str, str], source_label: str,
                       api_key: str, model: str, sync: dict | None = None, period_scope: dict | None = None,
                       batch_scope: dict | None = None) -> None:
    with st.container(border=True, key="report_commentary"):
        title, badge = st.columns([4, 1], vertical_alignment="center")
        title.subheader("Nhận định thị trường")
        badge.markdown('<div class="report-ai-badge">✦ &nbsp; GEMINI AI</div>', unsafe_allow_html=True)
        st.caption("Diễn giải số liệu thu thập, so sánh khu vực và chỉ ra giới hạn của dữ liệu.")
        if sync:
            st.success("Đang đồng bộ với bộ lọc Superset · Nhận định tự động", icon=":material/sync:")
            context = _synced_context(sync, dashboard)
            if context is None:
                return
            filters = context["filters"]
            source_label = context["source"]
            scope_text = _superset_scope_text(filters)
        else:
            selected, filters = _scope_controls(rows)
            context = build_report_context(selected, dashboard["title"], filters, source_label)
            if period_scope:
                context.update(temporal_context(period_scope["dataset"], period_scope["period_id"], filters))
            scope_text = [ROOM_TYPES.get(v, PRICE_BASIS_LABELS.get(v, v)) for v in filters.values() if v != "Tất cả"]
        if batch_scope:
            context.update({k: v for k, v in batch_scope.items() if k != "auto_update"})
            st.caption(f"Phạm vi cố định: {batch_scope['batch_label']}")
        period = context["collection_period"]
        sample_size = context["sample_size"]
        st.markdown(f"**{sample_size:,} tin trong phạm vi** · " + " · ".join(scope_text))
        if context.get("data_origin") == "synthetic":
            st.caption(f"Mốc mô phỏng: {context.get('snapshot_date', 'chưa rõ')} · {context.get('period_label', '')}")
            st.caption(NOTICE)
        elif period["from"]:
            st.caption(f"Thời gian thu thập: {period['from']} → {period['to']} · Nguồn số liệu: {source_label}")
        if not sync:
            st.info("Bạn đang dùng bộ lọc riêng. Khi áp dụng bộ lọc trên dashboard có kết nối đồng bộ, AI sẽ tự chuyển sang phân tích phạm vi Superset.", icon=":material/info:")

        fingerprint = report_fingerprint(context, model)
        cache = st.session_state.setdefault("market_report_cache", {})
        stored = cache.get(fingerprint)
        attempts = st.session_state.setdefault("market_report_attempts", {})
        has_key = bool(api_key.strip())
        if not has_key:
            st.caption("Thiết lập Gemini API Key trong Cấu hình dịch vụ. Khi đang đồng bộ Superset, AI sẽ tự tạo nhận định khi có khóa; ở chế độ riêng, nhấn Tạo nhận định.")
        if not sample_size:
            st.warning("Chưa có dữ liệu trong phạm vi này. Hãy thay đổi khu vực, loại phòng hoặc nguồn thu thập.")

        action, hint = st.columns([1.25, 3], vertical_alignment="center")
        clicked = action.button("Tạo lại nhận định" if stored else "Tạo nhận định", type="primary",
                                icon=":material/auto_awesome:", width="stretch",
                                disabled=not sample_size or not has_key, key="generate_market_report")
        hint.caption("Tự cập nhật khi đổi bộ lọc Superset; dùng lại kết quả đã lưu cho cùng phạm vi." if sync else "Kết quả được lưu trong phiên theo báo cáo, phạm vi dữ liệu và mô hình.")
        auto_generate = bool((sync or (batch_scope and batch_scope.get("auto_update")) or (period_scope and period_scope.get("auto_update"))) and sample_size and has_key and not stored and fingerprint not in attempts)
        if clicked or auto_generate:
            attempts[fingerprint] = None
            while len(attempts) > 100:
                del attempts[next(iter(attempts))]
            try:
                with st.spinner("Gemini đang phân tích số liệu tổng hợp…"):
                    result = generate_market_commentary(context, api_key, model)
                stored = {"result": result, "created_at": datetime.now(ZoneInfo("Asia/Bangkok")).strftime("%d/%m/%Y %H:%M")}
                cache[fingerprint] = stored
                while len(cache) > 12:
                    del cache[next(iter(cache))]
            except ReportError as exc:
                attempts[fingerprint] = str(exc)
        if attempts.get(fingerprint):
            st.error(attempts[fingerprint])

        if stored:
            st.caption(f"Tạo lúc {stored['created_at']} · {model} · Nhận định AI cần được đối chiếu với số liệu nguồn.")
            result = stored["result"]
            st.markdown(result["summary"])
            left, right = st.columns(2, gap="large")
            for column, keys in ((left, ("key_findings", "regional_comparison")), (right, ("budget_analysis", "data_limitations"))):
                with column:
                    for key in keys:
                        st.markdown(f"#### {REPORT_SECTIONS[key]}")
                        for item in result[key]:
                            st.markdown(f"- {item}")
            st.download_button("Tải nhận định & số liệu", _export_report(result, context, stored["created_at"], model),
                               file_name=f"nhan_dinh_{dashboard['slug']}.md", mime="text/markdown", icon=":material/download:")
        else:
            st.html('''<div class="report-ai-empty"><div>✦</div><h4>Số liệu thành nhận định</h4>
                <p>Chọn phạm vi và tạo nhận định để xem điểm nổi bật,<br>so sánh khu vực và các lưu ý khi đọc báo cáo.</p></div>''')
        with st.expander("Số liệu làm căn cứ cho nhận định"):
            st.caption("Dữ liệu tổng hợp được tính từ đúng các bản ghi trong phạm vi đã chọn. Giá theo phòng và theo người được thống kê riêng.")
            st.json(context, expanded=False)
        if context.get("time_series"):
            with st.expander("Đối chiếu các kỳ trong kịch bản mô phỏng", expanded=True):
                st.dataframe(context["time_series"], hide_index=True, width="stretch")
                st.caption("Mỗi kỳ là một snapshot. Kỳ tháng dùng snapshot cuối có sẵn, không cộng lại số tin của các tuần.")
        st.caption("Tin đăng phản ánh nguồn cung chào thuê. Kết luận về nhu cầu thực tế hoặc xu hướng thời gian cần thêm dữ liệu phù hợp.")


def render_bi_view(supabase_provider: SupabaseProvider, default_url: str = DEFAULT_SUPERSET_URL,
                   gemini_api_key: str = "", gemini_model: str = DEFAULT_GEMINI_MODEL, period_scope: dict | None = None,
                   batch_scope: dict | None = None) -> None:
    rows = supabase_provider.get_listings_list()
    dashboards = list(SUPERSET_DASHBOARDS)
    if period_scope:
        dashboards = [{**item, "slug": f"demo-{item['slug'].removeprefix('phongtro-')}-{period_scope['period_id']}"}
                      for item in dashboards]
    options = [item["slug"] for item in dashboards]
    if st.session_state.get("report_dashboard_slug") not in options:
        st.session_state.pop("report_dashboard_slug", None)
    st.markdown('<div class="report-section-label">KHÔNG GIAN PHÂN TÍCH</div>', unsafe_allow_html=True)
    selected_slug = st.segmented_control("Chọn chủ đề báo cáo", options,
                             format_func=lambda slug: next(d["title"] for d in dashboards if d["slug"] == slug),
                             default=options[0], key="report_dashboard_slug", label_visibility="collapsed")
    selected_slug = selected_slug or options[0]
    dashboard = next(d for d in dashboards if d["slug"] == selected_slug)
    sync = _render_dashboard(default_url, dashboard, batch_scope.get("batch_id") if batch_scope else None)
    _render_commentary(rows, dashboard, supabase_provider.get_status_summary()["source"], gemini_api_key, gemini_model, sync, period_scope, batch_scope)
