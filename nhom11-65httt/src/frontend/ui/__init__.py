"""Streamlit UI views and safe formatting components for TV4."""

from .components import (
    FEE_LABELS,
    GEO_CONFIDENCE_LABELS,
    QUALITY_FLAG_LABELS,
    build_amenity_rows,
    check_superset_health,
    count_missing_fields,
    format_amenity_state,
    format_deposit,
    format_fees_breakdown,
    format_price_with_basis,
    format_quality_flags,
    format_room_type,
    format_vnd,
    has_usable_coordinates,
    is_safe_http_url,
)

try:
    import streamlit  # noqa: F401
    from .ai_market_view import render_ai_market_view
    from .bi_view import render_bi_view
    from .data_explorer_view import render_data_explorer_view
    from .rag_chat_view import render_rag_chat_view

    __all__ = [
        "render_bi_view",
        "render_ai_market_view",
        "render_rag_chat_view",
        "render_data_explorer_view",
    ]
except ImportError:
    __all__ = []
