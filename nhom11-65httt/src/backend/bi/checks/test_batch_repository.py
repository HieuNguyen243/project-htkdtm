"""Repository access boundaries, parameter binding and outage behavior."""
from datetime import datetime,timezone
from pathlib import Path
import sys
from unittest.mock import MagicMock

import psycopg
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from bi.batch_repository import DatabaseBatchRepository, DatabaseUnavailable, BatchUnavailable, VIETNAMESE, PLAIN


def metadata():
    return dict(batch_id="batch_202612_02_real",batch_no=2,label="Đợt 2",data_origin="real",
        dataset_version="v2",raw_in_scope_count=111,raw_excluded_count=205,listing_count=110,
        publication_from=None,publication_through=None,coverage_note="Coverage",
        published_at=datetime(2026,12,14,tzinfo=timezone.utc),checksum="a"*64,raw_checksum="b"*64)


@pytest.fixture
def connection():
    cur=MagicMock()
    cur.fetchone.return_value=metadata()
    cur.fetchall.return_value=[]
    conn=MagicMock()
    conn.__enter__.return_value=conn
    conn.cursor.return_value.__enter__.return_value=cur
    return DatabaseBatchRepository(lambda:conn),cur


def selects(cur):
    return [(str(call.args[0]) if isinstance(call.args[0],str) else call.args[0].as_string(),call.args[1] if len(call.args)>1 else None)
            for call in cur.execute.call_args_list if "SELECT" in str(call.args[0])]


def test_published_gate_precedes_listings_and_is_read_only(connection):
    repo,cur=connection
    cur.fetchone.return_value=dict(metadata(),listing_count=0)
    assert repo.get_listings("batch_202612_02_real")==[]
    queries=selects(cur)
    assert "vw_available_batches" in queries[0][0]
    assert "vw_listing_by_batch" in queries[1][0]
    assert "batch_id=%s" in queries[1][0] and queries[1][1]==["batch_202612_02_real"]
    assert any("READ ONLY" in str(c.args[0]) for c in cur.execute.call_args_list)


def test_unpublished_batch_and_invalid_id_are_rejected(connection):
    repo,cur=connection
    cur.fetchone.return_value=None
    with pytest.raises(BatchUnavailable): repo.get_listings("unpublished")
    assert len(selects(cur))==1
    with pytest.raises(BatchUnavailable): repo.get_batch("x' OR true --")


def test_raw_search_and_filters_are_bound_parameters(connection):
    repo,cur=connection
    repo.get_raw_page("batch_202612_02_real",{"sources":["muaban' OR true --"],"districts":["Cầu Giấy"],"query":"Phòng 100%_"},limit=25,page=3)
    statement,params=selects(cur)[-1]
    assert "OR true" not in statement and "Cầu Giấy" not in statement
    assert ["muaban' OR true --"] in params and ["Cầu Giấy"] in params
    assert "%phong%" in params and "%100\\%\\_%" in params
    assert params[-2:]==[26,50]
    assert "ORDER BY observation_id" in statement and "LIMIT %s OFFSET %s" in statement
    assert len(VIETNAMESE)==len(PLAIN)


def test_keyset_cursor_and_detail_keep_batch_scope(connection):
    repo,cur=connection
    repo.get_raw_page("batch_202612_02_real",cursor=100,limit=25)
    statement,params=selects(cur)[-1]
    assert "observation_id>%s" in statement and params==["batch_202612_02_real",100,26,0]
    cur.fetchone.side_effect=[metadata(),None]
    with pytest.raises(BatchUnavailable): repo.get_raw_detail("batch_202612_02_real",1)
    statement,params=selects(cur)[-1]
    assert "batch_id=%s" in statement and params==("batch_202612_02_real",1)


def test_export_has_no_page_limit(connection):
    repo,cur=connection
    repo.export_raw("batch_202612_02_real",{"districts":["Cầu Giấy"]})
    statement,params=selects(cur)[-1]
    assert "LIMIT" not in statement and "OFFSET" not in statement
    assert params[0]=="batch_202612_02_real"


def test_connection_failure_never_exposes_driver_details():
    def fail(): raise psycopg.OperationalError("password=DO_NOT_SHOW private-host")
    with pytest.raises(DatabaseUnavailable) as error:
        DatabaseBatchRepository(fail).list_available_batches()
    assert "DO_NOT_SHOW" not in str(error.value) and "private-host" not in str(error.value)
