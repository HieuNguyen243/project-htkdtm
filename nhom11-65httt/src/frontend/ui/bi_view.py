"""A unified Superset dashboard followed by auditable, on-demand Gemini commentary."""
from __future__ import annotations

from datetime import datetime
from html import escape
import json
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

from config import DEFAULT_GEMINI_MODEL, DEFAULT_SUPERSET_URL, PRICE_BASIS_LABELS, ROOM_TYPES, SUPERSET_DASHBOARD
from providers.market_report import REPORT_SECTIONS, ReportError, build_report_context, generate_market_commentary, report_fingerprint
from providers.batch_provider import BatchProvider
from providers.superset_sync import SupersetSyncClient, SyncError, sync_configured
from components.superset_bridge import render_superset_bridge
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


def _render_synced_embed(base_url: str, dashboard: dict[str, str], instance: str, state: dict, batch_id: str | None = None) -> None:
    if not batch_id:
        st.info("Chọn đợt dữ liệu trước khi tải dashboard Superset.")
        return
    clients = st.session_state.setdefault("superset_sync_clients", {})
    state["embed_rendered"] = False
    try:
        if base_url not in clients:
            clients[base_url] = SupersetSyncClient(base_url)
        client = clients[base_url]
        bundle = client.prepare(dashboard["slug"], batch_id)
        state["embed_rendered"] = True
        event = render_superset_bridge(base_url, bundle, instance)
        if isinstance(event, dict) and event.get("slug") == dashboard["slug"] and event.get("instance") == instance:
            if event.get("type") == "refresh_token" and state.get("refreshed_revision") != event.get("revision"):
                state["refreshed_revision"] = event.get("revision")
                client.refresh(dashboard["slug"], batch_id)
                st.rerun()
            if event.get("type") == "bridge_error":
                state["bridge_error"] = "Kết nối dashboard Superset bị gián đoạn. Vui lòng tải lại dashboard."
            else:
                state.pop("bridge_error", None)
        if state.get("bridge_error"):
            st.warning(state["bridge_error"])
        else:
            st.caption("Bộ lọc biểu đồ hoạt động độc lập với nhận định AI.")
    except SyncError as exc:
        st.warning(str(exc))
    return None


def _render_dashboard(base_url: str, dashboard: dict[str, str], batch_id: str | None = None) -> None:
    instance = _sync_instance(base_url, dashboard["slug"], batch_id)
    state = st.session_state.setdefault("superset_sync_states", {}).setdefault(instance, {})
    with st.container(border=True, key="report_dashboard"):
        heading, action = st.columns([4, 1], vertical_alignment="center")
        with heading:
            st.markdown('<div class="report-section-label">DASHBOARD BI · APACHE SUPERSET</div>', unsafe_allow_html=True)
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
                <p>Dashboard tương tác (Giá thuê · Khả năng chi trả · Chất lượng dữ liệu) sẽ hiển thị khi Apache Superset sẵn sàng.</p></div>''')
            retry, support_col = st.columns([1.2, 2.8], vertical_alignment="center")
            if retry.button("Kiểm tra lại kết nối", icon=":material/refresh:", width="stretch"):
                superset_available.clear()
                st.rerun()
            with support_col:
                with st.expander("Hỗ trợ kết nối báo cáo"):
                    st.write("Kiểm tra địa chỉ Superset trong Cấu hình dịch vụ. Nếu cần đăng nhập, hãy mở báo cáo toàn màn hình trước.")
                    force_embed = st.checkbox("Thử nhúng trực tiếp trong trình duyệt", key="report_force_embed")
        if online or force_embed:
            if sync_configured():
                _render_synced_embed(base_url, dashboard, instance, state, batch_id)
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
                st.write("Mở toàn màn hình để xác nhận quyền truy cập và kiểm tra cấu hình cho phép nhúng trên máy chủ Superset.")
    return None


def _scope_controls(rows: list[dict]) -> tuple[list[dict], dict[str, str]]:
    with st.expander("Chọn phạm vi nhận định", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        district = c1.selectbox("Khu vực", ["Tất cả"] + sorted({r["district"] for r in rows if r.get("district")}), key="report_district")
        room_type = c2.selectbox("Loại phòng", ["Tất cả"] + sorted({r["room_type"] for r in rows if r.get("room_type")}),
                                format_func=lambda v: ROOM_TYPES.get(v, v), key="report_room_type")
        source = c3.selectbox("Nguồn thu thập", ["Tất cả"] + sorted({r["source_name"] for r in rows if r.get("source_name")}), key="report_source")
        basis = c4.selectbox("Cơ sở giá", ["room", "person", "Tất cả"],
                            index=2,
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


def _render_commentary(rows: list[dict], dashboard: dict[str, str], source_label: str,
                       api_key: str, model: str,
                       batch_scope: dict | None = None, batch_audit: dict | None = None) -> None:
    with st.container(border=True, key="report_commentary"):
        title, badge = st.columns([4, 1], vertical_alignment="center")
        with title:
            st.subheader("Nhận định thị trường")
            st.caption("Tổng hợp xu hướng giá thuê, so sánh khu vực và giới hạn dữ liệu từ số liệu thực tế.")
        badge.markdown('<div class="report-ai-badge">✦ &nbsp; GEMINI AI</div>', unsafe_allow_html=True)

        selected, filters = _scope_controls(rows)
        context = build_report_context(selected, "Nhận định thị trường phòng trọ", filters, source_label)
        if batch_audit:
            context["batch_audit"] = batch_audit
        scope_text = [ROOM_TYPES.get(v, PRICE_BASIS_LABELS.get(v, v)) for v in filters.values() if v != "Tất cả"]
        if batch_scope:
            context.update(batch_scope)
        period = context["collection_period"]
        sample_size = context["sample_size"]

        scope_suffix = (" · " + " · ".join(scope_text)) if scope_text else ""
        st.markdown(f"**{sample_size:,} tin trong phạm vi**{scope_suffix}")

        chips: list[str] = []
        if batch_scope:
            chips.append(f'<span class="scope-chip"><strong>Đợt:</strong> {escape(str(batch_scope["batch_label"]))}</span>')
        if period["from"]:
            chips.append(f'<span class="scope-chip"><strong>Thu thập:</strong> {escape(str(period["from"]))} → {escape(str(period["to"]))}</span>')
        chips.append(f'<span class="scope-chip"><strong>Nguồn:</strong> {escape(str(source_label))}</span>')
        if context.get("batch_audit"):
            chips.append('<span class="scope-chip">Nhật ký nhập toàn đợt</span>')
        st.html(f'<div class="scope-chips">{"".join(chips)}</div>')

        fingerprint = report_fingerprint(context, model)
        cache = st.session_state.setdefault("market_report_cache", {})
        stored = cache.get(fingerprint)
        attempts = st.session_state.setdefault("market_report_attempts", {})
        has_key = bool(api_key.strip())

        if not sample_size:
            st.warning("Chưa có dữ liệu trong phạm vi này. Hãy thay đổi khu vực, loại phòng hoặc nguồn thu thập.")

        action, hint = st.columns([1.25, 3], vertical_alignment="center")
        clicked = action.button("Tạo lại nhận định" if stored else "Tạo nhận định", type="primary",
                                icon=":material/auto_awesome:", width="stretch",
                                disabled=not sample_size or not has_key, key="generate_market_report")
        if not has_key:
            hint.caption("Thiết lập Gemini API Key trong Cấu hình dịch vụ (sidebar) để kích hoạt tạo nhận định.")
        else:
            hint.caption("Phạm vi lọc chỉ áp dụng cho nhận định AI và được lưu trong phiên.")

        if clicked:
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
            st.html(
                f'<div class="ai-meta-line">✦ Cập nhật {escape(stored["created_at"])} · Mô hình <strong>{escape(model)}</strong> · Đối chiếu số liệu nguồn</div>'
            )
            result = stored["result"]
            with st.container(border=True, key="report_summary_box"):
                st.markdown(result["summary"])
            left, right = st.columns(2, gap="medium")
            for column, keys in ((left, ("key_findings", "regional_comparison")), (right, ("budget_analysis", "data_limitations"))):
                with column:
                    for key in keys:
                        with st.container(border=True, key=f"report_sec_{key}"):
                            st.markdown(f"#### {REPORT_SECTIONS[key]}")
                            for item in result[key]:
                                st.markdown(f"- {item}")
            dl_col, raw_col = st.columns([1.3, 2.7], vertical_alignment="top")
            with dl_col:
                st.download_button(
                    "Tải nhận định & số liệu",
                    _export_report(result, context, stored["created_at"], model),
                    file_name=f"nhan_dinh_{dashboard['slug']}.md",
                    mime="text/markdown",
                    icon=":material/download:",
                    width="stretch",
                )
            with raw_col:
                with st.expander("Số liệu làm căn cứ cho nhận định"):
                    st.caption("Dữ liệu tổng hợp tính từ đúng bản ghi trong phạm vi đã chọn; giá theo phòng và theo người tách riêng.")
                    st.json(context, expanded=False)
        else:
            st.html('''<div class="report-ai-empty"><div>✦</div><h4>Số liệu thành nhận định</h4>
                <p>Chọn phạm vi và nhấn <strong>Tạo nhận định</strong> để xem điểm nổi bật, so sánh khu vực và lưu ý dữ liệu.</p></div>''')
            with st.expander("Số liệu làm căn cứ cho nhận định"):
                st.caption("Dữ liệu tổng hợp tính từ đúng bản ghi trong phạm vi đã chọn; giá theo phòng và theo người tách riêng.")
                st.json(context, expanded=False)


def render_bi_view(provider: BatchProvider, default_url: str = DEFAULT_SUPERSET_URL,
                   gemini_api_key: str = "", gemini_model: str = DEFAULT_GEMINI_MODEL,
                   batch_scope: dict | None = None) -> None:
    rows = provider.get_listings_list()
    dashboard = SUPERSET_DASHBOARD
    repository = getattr(provider,"repository",None)
    batch_audit = (repository.get_batch_audit(batch_scope["batch_id"])
                   if repository and batch_scope else None)
    _render_dashboard(default_url, dashboard, batch_scope.get("batch_id") if batch_scope else None)
    _render_commentary(rows, dashboard, provider.get_status_summary()["source"], gemini_api_key, gemini_model, batch_scope, batch_audit)
