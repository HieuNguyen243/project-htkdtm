"""In-memory repository fixtures, prepared before tests deny all dataset files."""
from copy import deepcopy
from collections import Counter
from datetime import datetime,timezone
import unicodedata
import json

from bi.importer.real_batch_migration import prepare_packages
from bi.batch_repository import BatchUnavailable,normalize_value


def superset_dashboard_responses():
    views = {9: "vw_batch_market_price", 10: "vw_batch_affordability",
             11: "vw_batch_listing_quality", 12: "vw_import_batch_quality"}
    columns = {"listing_id", "district", "room_type", "source_name", "price_basis",
               "rent_vnd_month", "area_m2", "batch_id", "data_origin"}
    responses = {
        "/dashboard/phongtro-market": {"result": {"id": 1}},
        "/dashboard/phongtro-market/embedded": {"result": {"uuid": "dashboard-uuid"}},
    }
    charts = []
    for dataset_id, view in views.items():
        fixed = [{"expressionType": "SIMPLE", "clause": "WHERE", "subject": "data_origin",
                  "operator": "IN", "comparator": ["real"]}]
        if dataset_id in (9, 10):
            fixed.append({"expressionType": "SIMPLE", "clause": "WHERE", "subject": "price_basis",
                          "operator": "IN", "comparator": ["room"]})
        form = {"datasource": f"{dataset_id}__table", "viz_type": "big_number_total",
                "metric": {"sqlExpression": "COUNT(DISTINCT listing_id)" if dataset_id != 12 else "SUM(error_count)"},
                "adhoc_filters": fixed}
        charts.append({"id": dataset_id + 100, "params": json.dumps(form)})
        fields = columns if dataset_id != 12 else {"batch_id", "data_origin", "total_rows", "accepted_rows", "rejected_rows"}
        responses[f"/dataset/{dataset_id}"] = {"result": {"schema": "analytics", "table_name": view,
                                                           "columns": [{"column_name": c} for c in fields]}}
    responses["/dashboard/phongtro-market/charts"] = {"result": charts}
    return responses


class MemoryRepository:
    def __init__(self):
        self.batches=[]; self.listings={}; self.raw={}; self.calls=[]
        packages,_=prepare_packages()
        observation_id=0
        for p in packages:
            c=deepcopy(p["catalog"]); batch_id=c["id"]
            c.update(batch_id=batch_id,cache_token=batch_id+":v1",published_at="2026-12-14T17:13:56+07:00",
                checksum=p["checksum"],raw_checksum=p["raw_checksum"],dataset_version=p["manifest"]["dataset_version"])
            self.batches.append(c)
            self.listings[batch_id]=[{**{k:normalize_value(v) for k,v in r.items()},"batch_id":batch_id,
                "dataset_version":c["dataset_version"],"data_origin":"real"} for r in p["clean"]]
            self.raw[batch_id]=[]
            for o in p["observations"]:
                observation_id+=1
                if o["eligibility_status"]=="eligible":
                    self.raw[batch_id].append(dict(o,observation_id=observation_id))
        self.batches.reverse()

    def list_available_batches(self): return deepcopy(self.batches)

    def get_batch(self,batch_id):
        for b in self.batches:
            if b["id"]==batch_id: return deepcopy(b)
        raise BatchUnavailable("Đợt không được công bố.")

    def get_listings(self,batch_id,filters=None):
        self.get_batch(batch_id)
        self.calls.append(("listings",batch_id))
        return deepcopy(self.listings[batch_id])

    def get_batch_audit(self,batch_id):
        batch=self.get_batch(batch_id)
        return dict(batch_id=batch_id,data_origin="real",total_rows=batch["listing_count"],
            accepted_rows=batch["listing_count"],rejected_rows=0,error_count=0,audit_scope="whole_batch")

    def _rows(self,batch_id,filters=None):
        self.get_batch(batch_id); f=filters or {}
        def clean(s):
            return "".join(c for c in unicodedata.normalize("NFD",s.lower().replace("đ","d")) if unicodedata.category(c)!="Mn")
        return [r for r in self.raw[batch_id] if
            (not f.get("sources") or r["source_name"] in f["sources"]) and
            (not f.get("districts") or r["district"] in f["districts"]) and
            all(w in clean(" ".join(r["raw_data"].values())) for w in clean(f.get("query","")).split())]

    def get_raw_options(self,batch_id,sources=None):
        rows=self._rows(batch_id)
        return dict(sources=sorted({r["source_name"] for r in rows}),
            districts=sorted({r["district"] for r in self._rows(batch_id,{"sources":sources or []})}),
            columns=sorted({k for r in rows for k in r["raw_data"]}))

    def get_raw_summary(self,batch_id,filters=None):
        rows=self._rows(batch_id,filters)
        return dict(count=len(rows),sources=len({r["source_name"] for r in rows}),districts=len({r["district"] for r in rows}))

    def get_raw_page(self,batch_id,filters=None,cursor=None,*,limit=25,page=1):
        self.calls.append(("page",batch_id,deepcopy(filters),limit,page))
        rows=self._rows(batch_id,filters)
        if cursor is not None: rows=[r for r in rows if r["observation_id"]>cursor]
        offset=0 if cursor is not None else (page-1)*limit
        return dict(rows=deepcopy(rows[offset:offset+limit]),next_cursor=None)

    def get_raw_detail(self,batch_id,observation_id):
        for r in self._rows(batch_id):
            if r["observation_id"]==observation_id: return deepcopy(r)
        raise BatchUnavailable("Quan sát ngoài đợt.")

    def export_raw(self,batch_id,filters=None): return deepcopy(self._rows(batch_id,filters))
