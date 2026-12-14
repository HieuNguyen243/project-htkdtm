"""Actual HTTP requests against a local fake Superset, with no real data export."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json,re,threading,time

import pytest

from providers.superset_sync import SupersetSyncClient,SyncError
from database_fixtures import superset_dashboard_responses


@pytest.fixture
def superset_server(monkeypatch):
    monkeypatch.setenv("SUPERSET_USERNAME","test-service")
    monkeypatch.setenv("SUPERSET_PASSWORD","test-password")
    monkeypatch.setenv("SUPERSET_ACCESS_TOKEN","")
    state={"tokens":{},"guest_payloads":[],"queries":[]}
    responses=superset_dashboard_responses()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send(self,data,status=200):
            body=json.dumps(data).encode()
            self.send_response(status);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            path=self.path.removeprefix("/api/v1")
            if path=="/security/csrf_token/": return self.send({"result":"test-csrf"})
            if self.headers.get("Authorization")!="Bearer SERVICE_TOKEN": return self.send({},403)
            if path in responses: return self.send(responses[path])
            return self.send({},404)
        def do_POST(self):
            payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            path=self.path.removeprefix("/api/v1")
            if path=="/security/login": return self.send({"access_token":"SERVICE_TOKEN"})
            if path=="/security/guest_token/":
                assert self.headers.get("Authorization")=="Bearer SERVICE_TOKEN"
                batch=re.search(r"batch_id = '([^']+)'",payload["rls"][0]["clause"]).group(1)
                token="GUEST_"+str(len(state["tokens"])+1)
                state["tokens"][token]=batch;state["guest_payloads"].append(payload)
                return self.send({"token":token})
            return self.send({},404)
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try: yield f"http://127.0.0.1:{server.server_port}",state
    finally: server.shutdown();server.server_close();thread.join(timeout=3)


def test_http_auth_guest_scope_cache_and_refresh(superset_server):
    url,state=superset_server
    client=SupersetSyncClient(url)
    bundle=client.prepare("phongtro-market","batch_2")
    assert client.prepare("phongtro-market","batch_2") is bundle
    bundle["expires_at"]=time.time()-1
    assert client.prepare("phongtro-market","batch_2")["guest_token"]!=bundle["guest_token"]
    old=client.prepare("phongtro-market","batch_1")
    assert old["guest_token"]!=bundle["guest_token"]
    assert [p["rls"][0]["clause"] for p in state["guest_payloads"]] == [
        "batch_id = 'batch_2' AND data_origin = 'real'",
        "batch_id = 'batch_2' AND data_origin = 'real'",
        "batch_id = 'batch_1' AND data_origin = 'real'",
    ]
    assert all(p["resources"]==[{"type":"dashboard","id":"dashboard-uuid"}] for p in state["guest_payloads"])
    assert state["queries"]==[]
    with pytest.raises(SyncError): client.prepare("phongtro-market","batch_1' OR true")


def test_unified_dashboard_uses_one_guest_for_all_four_datasets(superset_server):
    url,state=superset_server
    bundle=SupersetSyncClient(url).prepare("phongtro-market","batch_2")
    assert set(bundle["dataset_ids"])=={"vw_batch_market_price","vw_batch_affordability","vw_batch_listing_quality","vw_import_batch_quality"}
    assert state["guest_payloads"][0]["rls"][0]["clause"] == "batch_id = 'batch_2' AND data_origin = 'real'"
    assert state["queries"]==[]
