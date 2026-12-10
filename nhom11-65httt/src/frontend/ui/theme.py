"""Shared presentation styles for the rental market portal."""

import streamlit as st


def apply_theme() -> None:
    st.markdown(
        """<style>
        .stApp { background: #f5f7fa; color: #172b3a; }
        [data-testid="stHeader"] { background: #f5f7fa; }
        [data-testid="stSidebar"] { background: #eaf0f3; border-right: 1px solid #d7e1e7; }
        .block-container { max-width: 1440px; padding-top: 2.5rem; padding-bottom: 3rem; }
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
        }
        </style>""",
        unsafe_allow_html=True,
    )
