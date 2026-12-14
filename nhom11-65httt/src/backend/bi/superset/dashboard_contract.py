"""Shared identity and datasets of the single embedded market dashboard."""

DASHBOARD_SLUG = "phongtro-market"
DASHBOARD_TITLE = "Phân tích thị trường phòng trọ"
DASHBOARD_DESCRIPTION = "Giá thuê, khả năng chi trả và chất lượng dữ liệu theo đợt thu thập."

ANALYSIS_TABS = (
    {"id": "market", "title": "Giá thuê", "view": "vw_batch_market_price"},
    {"id": "affordability", "title": "Khả năng chi trả", "view": "vw_batch_affordability"},
    {"id": "quality", "title": "Chất lượng dữ liệu", "view": "vw_batch_listing_quality"},
)
AUDIT_VIEW = "vw_import_batch_quality"
DASHBOARD_VIEWS = tuple(tab["view"] for tab in ANALYSIS_TABS) + (AUDIT_VIEW,)

# Historical dashboards supply charts during a rerunnable migration.
LEGACY_DASHBOARD_SLUGS = ("phongtro-market", "phongtro-affordability", "phongtro-quality")
