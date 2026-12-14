"""Keep ordinary tests offline; legacy CSV fixtures opt in explicitly."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"backend"))


@pytest.fixture(autouse=True)
def isolate_external_services(request,monkeypatch):
    import config
    for name in ["GEMINI_API_KEY","SUPERSET_USERNAME","SUPERSET_PASSWORD","SUPERSET_ACCESS_TOKEN"]:
        monkeypatch.setenv(name,"")
    monkeypatch.setattr(config,"DEFAULT_GEMINI_API_KEY","")
    if request.module.__name__.rsplit(".",1)[-1] in {
        "test_market_report","test_superset_sync","test_chat_resilience","test_real_batches"
    }:
        monkeypatch.setenv("PORTAL_DATA_SOURCE","csv")
