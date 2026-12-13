"""A persistent Streamlit component using the official Superset Embedded SDK."""
from pathlib import Path
import streamlit.components.v1 as components

_component = components.declare_component("superset_filter_bridge", path=str(Path(__file__).parent))


def render_superset_bridge(base_url: str, bundle: dict, instance: str) -> dict | None:
    defaults = {f["id"]: f.get("defaultDataMask", {}) for f in bundle["native_filters"]}
    return _component(
        base_url=base_url, embedded_id=bundle["embedded_id"], slug=bundle["slug"],
        guest_token=bundle["guest_token"], default_mask=defaults,
        instance=instance, height=820, default=None, key=f"superset_bridge_{instance}",
    )
