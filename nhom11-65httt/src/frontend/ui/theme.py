"""Shared presentation styles for the rental market portal."""

import streamlit as st


def apply_theme() -> None:
    st.markdown(
        """<style>
        .stApp { background: #f6f8fa; color: #172b3a; }
        [data-testid="stHeader"] { background: #f6f8fa; }
        [data-testid="stSidebar"] { background: #eef2f5; border-right: 1px solid #dfe6ec; }
        .block-container { max-width: 1480px; padding-top: 2.5rem; padding-bottom: 5rem; }
        .stApp, button, input, textarea { font-family: "Segoe UI", Arial, sans-serif; }
        .portal-brand { display: flex; align-items: center; gap: 11px; margin: 6px 0 24px;
            color: #173c40; font-size: 17px; font-weight: 750; letter-spacing: .06em; }
        .portal-brand small { display: block; font-size: 8px; font-weight: 600;
            letter-spacing: .09em; margin-top: 3px; color: #637d88; }
        .portal-brand-mark { display: grid; place-items: center; background: #164f4a; color: #fff;
            width: 40px; height: 42px; border-radius: 10px; font-size: 28px; }
        .portal-eyebrow { display: flex; align-items: center; gap: 8px; color: #56757a;
            font-size: 11px; font-weight: 650; letter-spacing: .13em; margin-bottom: 9px; }
        .portal-eyebrow span { width: 7px; height: 7px; border-radius: 50%; background: #298478; }
        h1.portal-title { font-size: clamp(28px, 3vw, 40px) !important; margin: 0; padding: 0;
            line-height: 1.3; font-weight: 750; letter-spacing: -.04em; }
        .portal-subtitle { margin: 10px 0 18px; color: #627581; font-size: 15px; line-height: 1.6; }
        .portal-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 22px;
            margin: 0 0 16px; color: #687b87; font-size: 12px; }
        .portal-meta span:first-child { padding: 5px 9px; border: 1px solid #d4e6e0;
            border-radius: 5px; background: #edf5f1; color: #317565; font-size: 10px; font-weight: 650; letter-spacing: .06em; }
        .report-section-label { margin-top: 12px; color: #74848e; font-size: 10px;
            letter-spacing: .13em; font-weight: 650; }
        .st-key-report_dashboard, .st-key-report_commentary { background: #fff; border-radius: 16px;
            border: 1px solid #dfe6ed !important; padding: 24px !important; margin-top: 6px; }
        .st-key-report_commentary { border-top: 3px solid #267d70 !important; margin-top: 18px; }
        .st-key-report_dashboard h3, .st-key-report_commentary h3 { font-size: 1.25rem !important; }
        .report-offline { display: flex; flex-direction: column; justify-content: center; align-items: center;
            text-align: center; min-height: 310px; margin: 18px 0; padding: 24px;
            background: #f7f9fb; border: 1px dashed #d3dfe7; border-radius: 12px; }
        .report-offline-icon { display: grid; place-items: center; width: 58px; height: 58px;
            color: #7d96a1; background: #eaf0f4; border-radius: 14px; font-size: 34px; margin-bottom: 15px; }
        .report-offline h3 { font-size: 18px !important; padding: 0; margin: 0; }
        .report-offline p { font-size: 14px; color: #738591; margin: 10px 0 0; }
        .report-ai-badge { width: fit-content; margin-left: auto; white-space: nowrap;
            background: #edf4f1; color: #287968; border: 1px solid #d5e8e0;
            padding: 6px 10px; border-radius: 7px; font-size: 10px; font-weight: 700; letter-spacing: .07em; }
        .report-ai-empty { padding: 28px 16px; margin: 16px 0; background: #f7faf9;
            border: 1px solid #e4eeea; border-radius: 10px; text-align: center; }
        .report-ai-empty > div { font-size: 26px; color: #3f8d7c; margin-bottom: 8px; }
        .report-ai-empty h4 { font-size: 16px; padding: 0; margin: 0 0 8px; }
        .report-ai-empty p { color: #73867e; font-size: 13px; line-height: 1.7; margin: 0; }
        [data-testid="stSegmentedControl"] { margin: 5px 0 12px; }
        .st-key-history_filters, .st-key-history_records, .st-key-history_detail {
            background: #fff; border: 1px solid #dfe6ed !important;
            border-radius: 14px; padding: 22px !important; margin: 8px 0 14px; }
        .st-key-history_filters { border-top: 3px solid #267d70 !important; }
        h1, h2, h3 { letter-spacing: -.035em; color: #172b3a; }
        h1 { font-size: 2.5rem !important; font-weight: 750 !important; }
        h2 { font-size: 1.55rem !important; }
        h3 { font-size: 1.15rem !important; }
        [data-testid="stSidebar"] h1 { font-size: 1.55rem !important; }
        [data-testid="stCaptionContainer"] p { color: #526879 !important; }
        [data-testid="stMetric"] {
            background: #fff; border: 1px solid #dce5eb; border-radius: 14px;
            padding: 18px 20px; min-height: 118px;
        }
        [data-testid="stMetricValue"] { font-size: 1.65rem; color: #146b62; }
        [data-testid="stMetricLabel"] { color: #526879; }
        [data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; }
        [data-baseweb="tab-list"] { gap: 12px; border-bottom: 1px solid #d7e1e7; }
        [data-baseweb="tab"] { padding: 12px 18px; font-weight: 600; }
        [role="tab"][aria-selected="true"] { color: #146b62 !important; background: #e3f0eb; border-radius: 10px 10px 0 0; }
        [data-baseweb="tab-highlight"] { background-color: #146b62; }
        .stButton > button[kind="primary"] { background: #146b62; border-color: #146b62; }
        .stButton > button, .stLinkButton > a { border-radius: 9px; }
        [data-testid="stDataFrame"], [data-testid="stTable"] { border-radius: 12px; overflow: hidden; }
        [data-testid="stAlert"] { border-radius: 10px; }
        .st-key-rag_launcher {
            position: fixed; right: 24px; bottom: 22px; z-index: 1000;
            width: 58px;
        }
        .st-key-rag_launcher button {
            width: 58px; height: 58px; padding: 0; border-radius: 50% !important;
            background: #146b62; border: 1px solid #0e5d55; color: white;
            font-size: 1.55rem; box-shadow: 0 10px 30px rgba(15, 67, 63, .28);
        }
        .st-key-rag_launcher button:hover {
            background: #0f5b53; border-color: #0f5b53; color: white;
            transform: translateY(-2px);
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small),
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) {
            max-width: calc(100vw - 24px) !important;
            max-height: calc(100vh - 96px) !important;
            min-width: min(320px, calc(100vw - 24px));
            min-height: 340px;
            overflow: auto;
            resize: both;
            border: 1px solid #d7e1e7;
            border-radius: 16px;
            box-shadow: 0 18px 55px rgba(20, 43, 58, .18);
            background: #ffffff;
            color: #172b3a;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) { width: 420px !important; }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) { width: 720px !important; }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) p,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) p,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) h4,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) h4 {
            color: #172b3a !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stCaptionContainer"] p,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stCaptionContainer"] p {
            color: #526879 !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stHorizontalBlock"],
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stHorizontalBlock"] {
            flex-direction: row !important; flex-wrap: nowrap !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
            flex: 5 1 0 !important; width: 0 !important; min-width: 0 !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:not(:first-child),
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:not(:first-child) {
            flex: 1 1 0 !important; width: 0 !important; min-width: 0 !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stChatMessage"],
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stChatMessage"] {
            background: #f1f6f5;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stChatMessage"] :is(li, strong),
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stChatMessage"] :is(li, strong) {
            color: #172b3a !important;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) textarea,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) textarea {
            background: #ffffff; color: #172b3a;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) textarea::placeholder,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) textarea::placeholder {
            color: #6a7e89;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stBaseButton-secondary"],
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stBaseButton-secondary"] {
            background: #f3f7f8; color: #172b3a; border: 1px solid #d7e1e7;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stChatInput"] div,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stChatInput"] div {
            background: #ffffff;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stChatInputSubmitButton"],
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stChatInputSubmitButton"] {
            background: #146b62; color: #ffffff;
        }
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_small) [data-testid="stChatInputSubmitButton"]:disabled,
        [data-testid="stPopoverBody"]:has(.st-key-rag_window_large) [data-testid="stChatInputSubmitButton"]:disabled {
            background: #e3ebec; color: #87969d;
        }
        @media (max-width: 760px) {
            .block-container { padding: 1.5rem 1rem; }
            h1 { font-size: 1.9rem !important; }
            [data-baseweb="tab"] { padding: 10px; }
            .st-key-rag_launcher { right: 14px; bottom: 14px; }
            .st-key-report_dashboard, .st-key-report_commentary { padding: 15px !important; }
            .report-offline { min-height: 240px; }
            .portal-meta { gap: 8px 14px; }
            .st-key-history_filters, .st-key-history_records, .st-key-history_detail { padding: 14px !important; }
        }
        </style>""",
        unsafe_allow_html=True,
    )
