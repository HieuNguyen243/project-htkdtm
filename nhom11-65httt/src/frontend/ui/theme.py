"""Shared presentation styles for the rental market portal."""

import streamlit as st


def apply_theme() -> None:
    control_text = {"dark": "#f8fafc", "light": "#0f172a"}.get(
        st.context.theme.type, "light-dark(#0f172a, #f8fafc)"
    )
    st.markdown(
        """<style>
        /* === Base Canvas & Typography === */
        :root {
            --obs-primary: #0f6b63;
            --obs-primary-hover: #0b534d;
            --obs-primary-soft: #e8f3f0;
            --obs-primary-border: #c5e0d8;
            --obs-bg: #f4f7f9;
            --obs-surface: #ffffff;
            --obs-surface-subtle: #f8fafc;
            --obs-border: #e2e8f0;
            --obs-ink: #0f172a;
            --obs-slate: #334155;
            --obs-muted: #475569;
            --obs-control-text: __OBS_CONTROL_TEXT__;
            --obs-shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04), 0 4px 12px rgba(15, 23, 42, 0.03);
            --obs-shadow-md: 0 4px 20px rgba(15, 23, 42, 0.06);
        }

        .stApp {
            background: var(--obs-bg);
            color: var(--obs-ink);
        }
        [data-testid="stHeader"] {
            background: rgba(244, 247, 249, 0.85);
            backdrop-filter: blur(8px);
        }
        [data-testid="stSidebar"] {
            background: #eef3f5;
            border-right: 1px solid #dbe4ea;
            color: var(--obs-ink);
        }
        [data-testid="stSidebar"] .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2rem;
        }
        .block-container {
            max-width: 1440px;
            padding-top: 2rem;
            padding-bottom: 5.5rem;
        }
        .stApp, button, input, textarea, select {
            font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
        }
        h1, h2, h3, h4 {
            letter-spacing: -0.025em;
            color: var(--obs-ink);
        }
        h1 { font-size: 2.1rem !important; font-weight: 750 !important; }
        h2 { font-size: 1.4rem !important; font-weight: 700 !important; }
        h3 { font-size: 1.12rem !important; font-weight: 680 !important; }
        [data-testid="stSidebar"] h1 { font-size: 1.35rem !important; }
        [data-testid="stCaptionContainer"] p { color: var(--obs-control-text) !important; font-size: 0.84rem !important; }
        .stApp [data-testid="stCaptionContainer"] p {
            color: #000000 !important;
        }
        /* Fixed light surfaces need dark labels, including in Streamlit dark mode. */
        .stApp [data-testid="stWidgetLabel"],
        .stApp [data-testid="stWidgetLabel"] p,
        .stApp [data-testid="stExpander"] summary {
            color: var(--obs-ink) !important;
        }
        .stApp [role="tab"][aria-selected="false"],
        [data-testid="stSidebarCollapseButton"] button {
            color: var(--obs-slate) !important;
        }
        :is(.stApp, .st-key-rag_window_small, .st-key-rag_window_large)
        details[open] > summary:not(:hover):not(:focus-visible):not(:active),
        :is(.stApp, .st-key-rag_window_small, .st-key-rag_window_large)
        details[open] > summary:not(:hover):not(:focus-visible):not(:active) p {
            color: var(--obs-control-text) !important;
        }

        /* === Sidebar Brand & Compact Batch Card === */
        .portal-brand {
            display: flex;
            align-items: center;
            gap: 11px;
            margin: 2px 0 16px;
            padding-bottom: 14px;
            border-bottom: 1px solid #d8e2e8;
            color: #10393b;
            font-size: 16px;
            font-weight: 800;
            letter-spacing: 0.06em;
        }
        .portal-brand small {
            display: block;
            font-size: 9px;
            font-weight: 650;
            letter-spacing: 0.1em;
            margin-top: 2px;
            color: #3f5863;
        }
        .portal-brand-mark {
            display: grid;
            place-items: center;
            background: linear-gradient(135deg, #165e56 0%, #0d4540 100%);
            color: #ffffff;
            width: 38px;
            height: 38px;
            border-radius: 10px;
            font-size: 20px;
            box-shadow: 0 3px 10px rgba(15, 107, 99, 0.22);
            flex-shrink: 0;
        }

        .sb-batch-card {
            background: #ffffff;
            border: 1px solid #dbe4eb;
            border-radius: 12px;
            padding: 12px 14px;
            margin: 8px 0 12px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
        }
        .sb-status-pill {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 3px 9px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 650;
            background: var(--obs-primary-soft);
            color: var(--obs-primary);
            border: 1px solid var(--obs-primary-border);
            margin-bottom: 10px;
        }
        .sb-status-pill.csv {
            background: #eef2ff;
            color: #3b4cca;
            border-color: #d6ddfb;
        }
        .sb-status-dot {
            width: 6px;
            height: 6px;
            border-radius: 50%;
            background: currentColor;
        }
        .sb-stats-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 8px;
            margin-bottom: 10px;
        }
        .sb-stat-box {
            background: #f8fafc;
            border: 1px solid #e7edf2;
            border-radius: 8px;
            padding: 7px 9px;
        }
        .sb-stat-label {
            font-size: 10px;
            color: var(--obs-muted);
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .sb-stat-val {
            font-size: 15px;
            font-weight: 750;
            color: var(--obs-ink);
            font-variant-numeric: tabular-nums;
            margin-top: 1px;
        }
        .sb-meta-list {
            display: flex;
            flex-direction: column;
            gap: 4px;
            font-size: 11.5px;
            color: var(--obs-slate);
            line-height: 1.45;
            border-top: 1px solid #eef2f6;
            padding-top: 8px;
        }
        .sb-meta-row strong {
            color: var(--obs-ink);
            font-weight: 600;
        }
        .sb-guide-card {
            background: rgba(255, 255, 255, 0.72);
            border: 1px solid #dce5ec;
            border-radius: 10px;
            padding: 10px 12px;
            margin: 10px 0 8px;
            font-size: 12px;
            color: var(--obs-slate);
            line-height: 1.5;
        }
        .sb-guide-title {
            font-size: 11px;
            font-weight: 700;
            color: var(--obs-ink);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 5px;
        }
        .sb-guide-item {
            margin-bottom: 3px;
        }
        .sb-guide-item:last-child {
            margin-bottom: 0;
        }
        .sb-footer-label {
            font-size: 11.5px;
            color: var(--obs-muted);
            font-weight: 600;
            padding-top: 6px;
        }
        /* Subtle footer gear popover on sidebar instead of system config box */
        [data-testid="stSidebar"] [data-testid="stPopover"] > button {
            background: transparent !important;
            border: 1px solid transparent !important;
            color: var(--obs-muted) !important;
            padding: 2px 6px !important;
            min-height: 28px !important;
            box-shadow: none !important;
        }
        [data-testid="stSidebar"] [data-testid="stPopover"] > button:hover {
            background: #e3ebef !important;
            color: var(--obs-ink) !important;
        }

        .raw-desc-box {
            background: #f8fafc;
            border: 1px solid #e4ebf1;
            border-radius: 10px;
            padding: 12px 14px;
            font-size: 13.5px;
            line-height: 1.6;
            color: var(--obs-ink);
            white-space: pre-wrap;
            max-height: 260px;
            overflow-y: auto;
        }

        /* === Top Hero Banner === */
        .portal-hero {
            background: linear-gradient(135deg, #ffffff 0%, #f6fbf9 100%);
            border: 1px solid #dce6ec;
            border-radius: 16px;
            padding: 18px 24px;
            margin-bottom: 16px;
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 14px 20px;
            box-shadow: var(--obs-shadow-sm);
        }
        .portal-hero-left {
            min-width: 260px;
        }
        .portal-eyebrow {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            color: var(--obs-primary);
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.11em;
            text-transform: uppercase;
            margin-bottom: 4px;
        }
        .portal-eyebrow span {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #1ea896;
            box-shadow: 0 0 0 3px rgba(30, 168, 150, 0.16);
        }
        h1.portal-title {
            font-size: clamp(24px, 2.5vw, 32px) !important;
            margin: 0 !important;
            padding: 0 !important;
            line-height: 1.2 !important;
            font-weight: 800 !important;
            letter-spacing: -0.03em !important;
            color: var(--obs-ink) !important;
        }
        .portal-subtitle {
            margin: 5px 0 0;
            color: var(--obs-slate);
            font-size: 13.5px;
            line-height: 1.45;
        }
        .portal-meta {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 8px;
        }
        .portal-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 6px 11px;
            border-radius: 8px;
            font-size: 12px;
            font-weight: 600;
            color: var(--obs-slate);
            background: #ffffff;
            border: 1px solid #dbe4eb;
            font-variant-numeric: tabular-nums;
        }
        .portal-badge.verified {
            background: var(--obs-primary-soft);
            color: var(--obs-primary);
            border-color: var(--obs-primary-border);
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.05em;
        }

        /* === Navigation Tabs === */
        [data-baseweb="tab-list"] {
            gap: 6px;
            background: #e9eff4;
            padding: 5px;
            border-radius: 12px;
            border-bottom: none !important;
            width: fit-content;
            margin-bottom: 10px;
        }
        [data-baseweb="tab"] {
            padding: 9px 18px !important;
            font-weight: 650 !important;
            font-size: 13.5px !important;
            border-radius: 9px !important;
            color: var(--obs-slate) !important;
            background: transparent !important;
            border: none !important;
            transition: all 0.15s ease;
        }
        [data-baseweb="tab"]:hover {
            color: var(--obs-ink) !important;
        }
        [role="tab"][aria-selected="true"] {
            color: var(--obs-primary) !important;
            background: #ffffff !important;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.08);
        }
        [data-baseweb="tab-highlight"],
        [data-baseweb="tab-border"] {
            display: none !important;
        }

        /* === Section & Surface Cards === */
        .report-section-label {
            display: inline-block;
            color: var(--obs-primary);
            background: var(--obs-primary-soft);
            border: 1px solid var(--obs-primary-border);
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 10.5px;
            letter-spacing: 0.08em;
            font-weight: 700;
            margin-bottom: 6px;
        }
        .st-key-report_dashboard,
        .st-key-report_commentary,
        .st-key-history_filters,
        .st-key-history_records,
        .st-key-history_detail {
            background: var(--obs-surface);
            border-radius: 16px !important;
            border: 1px solid #dce5ed !important;
            padding: 22px 24px !important;
            box-shadow: var(--obs-shadow-sm);
        }
        .st-key-report_dashboard {
            margin-top: 6px;
        }
        .st-key-report_commentary {
            border-top: 3px solid var(--obs-primary) !important;
            margin-top: 18px;
        }
        .st-key-history_filters {
            border-top: 3px solid var(--obs-primary) !important;
            margin: 10px 0 14px;
            padding: 18px 22px !important;
        }
        .st-key-history_records,
        .st-key-history_detail {
            margin: 10px 0 14px;
        }
        .st-key-report_dashboard h3,
        .st-key-report_commentary h3 {
            font-size: 1.22rem !important;
            margin-bottom: 2px !important;
        }

        /* === Superset Offline State === */
        .report-offline {
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            text-align: center;
            min-height: 240px;
            margin: 14px 0;
            padding: 28px 20px;
            background: radial-gradient(circle at top, #ffffff 0%, #f5f8fa 100%);
            border: 1.5px dashed #cbd7e2;
            border-radius: 14px;
        }
        .report-offline-icon {
            display: grid;
            place-items: center;
            width: 52px;
            height: 52px;
            color: var(--obs-primary);
            background: var(--obs-primary-soft);
            border: 1px solid var(--obs-primary-border);
            border-radius: 14px;
            font-size: 26px;
            margin-bottom: 12px;
        }
        .report-offline h3 {
            font-size: 17px !important;
            padding: 0;
            margin: 0;
            color: var(--obs-ink);
        }
        .report-offline p {
            font-size: 13.5px;
            color: var(--obs-muted);
            margin: 6px 0 0;
            max-width: 460px;
        }

        /* === AI Commentary Badges, Chips & Insight Cards === */
        .report-ai-badge {
            width: fit-content;
            margin-left: auto;
            white-space: nowrap;
            background: linear-gradient(135deg, #ebf6f3 0%, #e1f1ec 100%);
            color: var(--obs-primary);
            border: 1px solid var(--obs-primary-border);
            padding: 5px 11px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 750;
            letter-spacing: 0.08em;
        }
        .scope-chips {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 6px 8px;
            margin: 2px 0 12px;
        }
        .scope-chip {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            background: #f6f9fb;
            border: 1px solid #e1e8ef;
            border-radius: 7px;
            padding: 4px 10px;
            font-size: 12px;
            color: var(--obs-slate);
        }
        .scope-chip strong {
            color: var(--obs-ink);
            font-weight: 600;
        }
        .report-ai-empty {
            padding: 26px 18px;
            margin: 12px 0;
            background: linear-gradient(180deg, #f8fbfa 0%, #f3f8f6 100%);
            border: 1px dashed #c9dfd8;
            border-radius: 12px;
            text-align: center;
        }
        .report-ai-empty > div {
            font-size: 24px;
            color: var(--obs-primary);
            margin-bottom: 6px;
        }
        .report-ai-empty h4 {
            font-size: 15.5px;
            font-weight: 700;
            padding: 0;
            margin: 0 0 6px;
        }
        .report-ai-empty p {
            color: var(--obs-muted);
            font-size: 13px;
            line-height: 1.6;
            margin: 0;
        }
        .st-key-report_summary_box {
            background: #f5faf8;
            border: 1px solid #d1e7e0 !important;
            border-left: 4px solid var(--obs-primary) !important;
            border-radius: 10px !important;
            padding: 14px 18px !important;
            margin: 8px 0 14px;
        }
        .st-key-report_summary_box p {
            margin: 0 !important;
            color: #162f3b;
            font-size: 14.5px;
            line-height: 1.6;
        }
        .st-key-report_sec_key_findings,
        .st-key-report_sec_regional_comparison,
        .st-key-report_sec_budget_analysis,
        .st-key-report_sec_data_limitations {
            background: #fafcfd;
            border: 1px solid #e4ebf1 !important;
            border-radius: 12px !important;
            padding: 14px 16px !important;
            margin-bottom: 12px;
        }
        .st-key-report_sec_key_findings h4,
        .st-key-report_sec_regional_comparison h4,
        .st-key-report_sec_budget_analysis h4,
        .st-key-report_sec_data_limitations h4 {
            font-size: 0.98rem !important;
            font-weight: 700 !important;
            color: var(--obs-primary) !important;
            margin-top: 0 !important;
            margin-bottom: 8px !important;
        }
        .ai-meta-line {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-size: 12px;
            color: var(--obs-muted);
            background: #f6f9fb;
            border: 1px solid #e3eaf0;
            border-radius: 999px;
            padding: 3px 11px;
            margin-bottom: 8px;
        }

        /* === Metrics (Raw Data Explorer) === */
        [data-testid="stMetric"] {
            background: var(--obs-surface);
            border: 1px solid #dce5ed;
            border-top: 3px solid #298478;
            border-radius: 12px;
            padding: 15px 18px;
            min-height: 102px;
            box-shadow: var(--obs-shadow-sm);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }
        [data-testid="stMetric"]:hover {
            transform: translateY(-1px);
            box-shadow: var(--obs-shadow-md);
        }
        [data-testid="stMetricValue"] {
            font-size: 1.65rem !important;
            font-weight: 750 !important;
            color: var(--obs-primary) !important;
            font-variant-numeric: tabular-nums;
        }
        [data-testid="stMetricLabel"] {
            color: var(--obs-muted) !important;
            font-weight: 600 !important;
            font-size: 12.5px !important;
        }

        /* === Detail View Provenance Card === */
        .raw-detail-meta {
            display: grid;
            grid-template-columns: 1fr;
            gap: 8px;
            background: #f8fafc;
            border: 1px solid #e4ebf1;
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 10px;
            font-size: 13px;
        }
        .raw-detail-row {
            display: flex;
            justify-content: space-between;
            gap: 12px;
            border-bottom: 1px dashed #e6edf3;
            padding-bottom: 5px;
        }
        .raw-detail-row:last-child {
            border-bottom: none;
            padding-bottom: 0;
        }
        .raw-detail-key {
            color: var(--obs-muted);
            font-weight: 600;
        }
        .raw-detail-val {
            color: var(--obs-ink);
            font-weight: 600;
            text-align: right;
        }

        /* === Buttons, Inputs, Alerts & Tables === */
        /* Follow the existing control background; change foreground colors only. */
        .stApp :is(
            [data-testid="stBaseButton-secondary"],
            [data-testid="stBaseButton-secondaryFormSubmit"],
            [data-testid="stPopoverButton"],
            .stLinkButton > a,
            .stDownloadButton > button
        ):not(.st-key-rag_launcher button):not(:disabled) {
            color: var(--obs-control-text) !important;
        }
        .stApp :is(
            [data-testid="stBaseButton-secondary"],
            [data-testid="stBaseButton-secondaryFormSubmit"],
            [data-testid="stPopoverButton"]
        ):disabled {
            color: var(--obs-muted) !important;
        }
        .stApp :is(
            [data-testid="stBaseButton-primary"],
            [data-testid="stBaseButton-primaryFormSubmit"]
        ) {
            color: #ffffff !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
        .stButton > button[kind="primary"] {
            background: var(--obs-primary);
            border-color: var(--obs-primary);
            font-weight: 600;
        }
        .stButton > button[kind="primary"]:hover {
            background: var(--obs-primary-hover);
            border-color: var(--obs-primary-hover);
        }
        .stButton > button, .stLinkButton > a, .stDownloadButton > button {
            border-radius: 9px;
            font-weight: 600;
        }
        [data-testid="stDataFrame"], [data-testid="stTable"] {
            border-radius: 10px;
            overflow: hidden;
            border: 1px solid #e2e8f0;
        }
        [data-testid="stAlert"] { border-radius: 10px; }

        /* === Floating Chatbot Launcher & Crisp Popover (No Stale Dimming) === */
        .st-key-rag_launcher {
            position: fixed;
            right: 24px;
            bottom: 22px;
            z-index: 1000;
            width: 58px;
        }
        .st-key-rag_launcher button {
            width: 58px;
            height: 58px;
            padding: 0;
            border-radius: 50% !important;
            background: linear-gradient(135deg, #166e65 0%, #0d524b 100%);
            border: 2px solid #ffffff;
            color: white;
            font-size: 1.5rem;
            box-shadow: 0 8px 26px rgba(15, 107, 99, 0.34);
            transition: transform 0.16s ease, box-shadow 0.16s ease;
        }
        .st-key-rag_launcher button:hover {
            background: linear-gradient(135deg, #115a52 0%, #09423c 100%);
            color: white;
            transform: translateY(-2px) scale(1.03);
            box-shadow: 0 12px 32px rgba(15, 107, 99, 0.42);
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small),
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) {
            max-width: calc(100vw - 24px) !important;
            max-height: calc(100vh - 96px) !important;
            min-width: min(320px, calc(100vw - 24px));
            min-height: 360px;
            overflow: auto;
            resize: both;
            border: 1px solid #d5e0e7;
            border-radius: 16px;
            box-shadow: 0 20px 55px rgba(15, 23, 42, 0.22);
            background: #ffffff;
            color: var(--obs-ink);
        }
        /* Prevent Streamlit's rerun dimming ("cứ bị mờ như load lại") inside the chatbot popover */
        [data-testid="stPopoverBody"] [data-stale="true"],
        [data-testid="stPopoverBody"] .element-container,
        [data-testid="stPopoverBody"] [data-testid="stVerticalBlock"] {
            opacity: 1 !important;
            filter: none !important;
            transition: none !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) { width: 430px !important; }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) { width: 720px !important; }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) p,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) p,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) h4,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) h4 {
            color: var(--obs-ink) !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stCaptionContainer"] p,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stCaptionContainer"] p {
            color: #000000 !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stHorizontalBlock"],
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stHorizontalBlock"] {
            flex-direction: row !important;
            flex-wrap: nowrap !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
            flex: 5 1 0 !important; width: 0 !important; min-width: 0 !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:not(:first-child),
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:not(:first-child) {
            flex: 1 1 0 !important; width: 0 !important; min-width: 0 !important;
        }
        [data-testid="stPopoverBody"] [data-testid="stChatMessage"] {
            background: #f4f8f7;
            border: 1px solid #e3ecea;
            border-radius: 12px;
            padding: 10px 12px;
            margin-bottom: 6px;
        }
        [data-testid="stPopoverBody"] [data-testid="stChatMessage"] :is(li, strong) {
            color: var(--obs-ink) !important;
        }
        [data-testid="stPopoverBody"] textarea {
            background: #ffffff;
            color: var(--obs-ink);
        }
        [data-testid="stPopoverBody"] textarea::placeholder {
            color: var(--obs-muted);
        }
        [data-testid="stPopoverBody"] [data-testid="stBaseButton-secondary"] {
            background: #f6f9fa;
            color: var(--obs-ink);
            border: 1px solid #dbe4ea;
            font-size: 12.5px;
            text-align: left;
        }
        [data-testid="stPopoverBody"] [data-testid="stBaseButton-secondary"]:hover {
            background: var(--obs-primary-soft);
            border-color: var(--obs-primary-border);
            color: var(--obs-primary);
        }
        [data-testid="stPopoverBody"] [data-testid="stChatInput"] div {
            background: #ffffff;
        }
        [data-testid="stPopoverBody"] [data-testid="stChatInputSubmitButton"] {
            background: var(--obs-primary);
            color: #ffffff;
        }
        [data-testid="stPopoverBody"] [data-testid="stChatInputSubmitButton"]:disabled {
            background: #e3ebec;
            color: var(--obs-slate);
        }

        /* === Responsive Adjustments === */
        @media (max-width: 760px) {
            .block-container { padding: 1.25rem 0.9rem; }
            h1 { font-size: 1.75rem !important; }
            .portal-hero { padding: 14px 16px; }
            [data-baseweb="tab-list"] { width: 100%; }
            [data-baseweb="tab"] { padding: 8px 12px !important; font-size: 12.5px !important; }
            .st-key-rag_launcher { right: 14px; bottom: 14px; }
            .st-key-report_dashboard,
            .st-key-report_commentary,
            .st-key-history_filters,
            .st-key-history_records,
            .st-key-history_detail { padding: 14px !important; }
            .report-offline { min-height: 200px; }
        }
        </style>""".replace("__OBS_CONTROL_TEXT__", control_text),
        unsafe_allow_html=True,
    )
