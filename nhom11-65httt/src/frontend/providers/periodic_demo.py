"""Read-only provider for a labelled simulation selected by week or month."""
from pathlib import Path
import streamlit as st

from ai.periodic_data import DEFAULT_ROOT, load_demo, period_rows
from providers.supabase_provider import SupabaseProvider


@st.cache_data(max_entries=2, show_spinner=False)
def _cached_demo(root: str, signature: tuple):
    return load_demo(Path(root))


def get_demo_dataset(root: Path = DEFAULT_ROOT):
    paths = [root / "manifest.json", *sorted(root.glob("collections/*/raw/*.csv"))]
    signature = tuple((str(path), path.stat().st_mtime_ns, path.stat().st_size) for path in paths)
    return _cached_demo(str(root.resolve()), signature)


class PeriodicDemoProvider(SupabaseProvider):
    def __init__(self, dataset: dict, period_id: str):
        super().__init__(supabase_url="", supabase_anon_key="")
        self.period = next(period for period in dataset["manifest"]["periods"] if period["id"] == period_id)
        self._cached_listings = {row["listing_id"]: self._normalize_listing_row(row) for row in period_rows(dataset, period_id)}

    def get_status_summary(self):
        return {"source": "MÔ PHỎNG · " + self.period["label"], "connection_mode": "synthetic_periodic",
                "is_supabase": False, "total_listings": len(self._cached_listings), "supabase_url": "",
                "fallback_path": "", "data_origin": "synthetic"}
