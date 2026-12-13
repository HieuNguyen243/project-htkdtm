"""Build separately named Superset dashboards for each simulated report period."""
import argparse
from copy import deepcopy
import getpass
import json
import os
from pathlib import Path
import sys
import uuid

PROJECT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT / "src/backend"))
from ai.periodic_data import DEFAULT_ROOT, load_demo
from build_dashboards import API, D1, D2, D3, MED, COUNT, form, layout, spec

VIEW = "vw_periodic_demo"


def chart_specs(topic):
    specs = deepcopy(D1 if topic == "market" else D2 if topic == "affordability" else [item for item in D3 if item["ds"] == "vw_listing_quality" and "freshness" not in str(item)])
    for item in specs:
        item["ds"] = VIEW
        if topic in {"market", "affordability"}:
            item["extra"].append({"clause": "WHERE", "expressionType": "SIMPLE", "subject": "price_basis", "operator": "IN", "comparator": ["room"]})
    if topic == "market":
        for name, metric in (("Giá trung vị qua các kỳ mô phỏng", MED), ("Số tin qua các kỳ mô phỏng", COUNT)):
            item = spec("DEMO – " + name, VIEW, "echarts_timeseries_bar", [(metric, name)], x="snapshot_at")
            item["trend"] = True
            specs.append(item)
    return specs


def chart_form(item, dataset_id, period, scenario):
    data = form(item, dataset_id)
    # This builder always targets the isolated synthetic view, regardless of
    # build_dashboards.py's global default origin.
    data["adhoc_filters"] = [f for f in data["adhoc_filters"] if f.get("subject") != "data_origin"]
    predicates = [("data_origin", ["synthetic"], "IN"), ("scenario_id", [scenario], "IN")]
    if item.get("trend"):
        predicates.extend([("period_kind", [period["kind"]], "IN"), ("snapshot_at", period["snapshot_date"] + " 23:59:59+07:00", "<=")])
        predicates.append(("price_basis", ["room"], "IN"))
    else:
        predicates.append(("period_id", [period["id"]], "IN"))
    data["adhoc_filters"] += [{"clause": "WHERE", "expressionType": "SIMPLE", "subject": col, "operator": op, "comparator": value}
                              for col, value, op in predicates]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=os.getenv("SUPERSET_URL", "http://localhost:8089"))
    parser.add_argument("--user", default=os.getenv("SUPERSET_USERNAME", "admin"))
    parser.add_argument("--database", required=True, help="Existing Superset database containing analytics.vw_periodic_demo")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    dataset = load_demo(args.data_dir)
    api = API(args.url, args.user, os.getenv("SUPERSET_PASSWORD") or getpass.getpass("Superset password: "))
    databases = [db for db in api.all("/database/") if db["database_name"] == args.database]
    if len(databases) != 1:
        raise RuntimeError("Expected exactly one configured database")
    database_id = databases[0]["id"]
    existing = [item for item in api.all("/dataset/") if item.get("schema") == "analytics" and item.get("table_name") == VIEW
                and item.get("database", {}).get("id") == database_id]
    dataset_id = existing[0]["id"] if existing else api.call("POST", "/dataset/", json={"database": database_id, "schema": "analytics", "table_name": VIEW})["id"]
    dashboards = api.all("/dashboard/")
    for period in dataset["manifest"]["periods"]:
        for topic, label in (("market", "Giá thuê"), ("affordability", "Ngân sách"), ("quality", "Chất lượng dữ liệu")):
            slug = f"demo-{topic}-{period['id']}"
            title = f"[MÔ PHỎNG] {label} · {period['label']}"
            old = next((dashboard for dashboard in dashboards if dashboard.get("slug") == slug), None)
            dashboard_id = api.upsert("/dashboard/", old, {"dashboard_title": title, "slug": slug, "published": True})
            owned = api.call("GET", f"/dashboard/{dashboard_id}/charts")["result"] if old else []
            charts = []
            for item in chart_specs(topic):
                name = item["name"].split(" – ", 1)[-1]
                previous = next((chart for chart in owned if chart.get("slice_name") == name), None)
                chart_id = api.upsert("/chart/", previous, {"slice_name": name, "viz_type": item["typ"],
                    "datasource_id": dataset_id, "datasource_type": "table", "dashboards": [dashboard_id],
                    "params": json.dumps(chart_form(item, dataset_id, period, dataset["manifest"]["scenario_id"]), ensure_ascii=False)})
                charts.append((chart_id, name, "", item["typ"]))
            native = [{"id": "NATIVE_FILTER-" + uuid.uuid5(uuid.NAMESPACE_URL, slug + column).hex,
                       "name": name, "filterType": "filter_select", "type": "NATIVE_FILTER",
                       "targets": [{"datasetId": dataset_id, "column": {"name": column}}],
                       "defaultDataMask": {"extraFormData": {}, "filterState": {}},
                       "controlValues": {"multiSelect": True, "enableEmptyFilter": False},
                       "cascadeParentIds": [], "scope": {"rootPath": ["ROOT_ID"], "excluded": []}}
                      for column, name in (("district", "Khu vực"), ("source_name", "Nguồn"), ("room_type", "Loại phòng"))]
            rows = [list(range(i, min(i + 3, len(charts)))) for i in range(0, len(charts), 3)]
            api.call("PUT", f"/dashboard/{dashboard_id}", json={"position_json": json.dumps(layout(rows, charts, title)),
                     "json_metadata": json.dumps({"native_filter_configuration": native, "cross_filters_enabled": False}), "published": True})
            api.call("POST", f"/dashboard/{dashboard_id}/embedded", json={"allowed_domains": ["http://localhost:8501", "http://127.0.0.1:8501"]})
            print(slug)


if __name__ == "__main__":
    main()
