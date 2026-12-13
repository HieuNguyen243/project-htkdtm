"""Enable embedding for the three reporting dashboards using server credentials.

Run deliberately during deployment, never from a browser request. Existing
dashboard origin restrictions are preserved when the configured origins are added.
"""
import argparse
import getpass
import os
import sys
from urllib.parse import urlparse

import requests


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Bật đồng bộ bộ lọc Superset cho cổng báo cáo")
    parser.add_argument("--url", default=os.getenv("SUPERSET_URL", "http://localhost:8089"))
    parser.add_argument("--user", default=os.getenv("SUPERSET_USERNAME"))
    parser.add_argument("--origin", action="append", default=[])
    args = parser.parse_args()
    if not args.user:
        parser.error("Thiết lập SUPERSET_USERNAME hoặc --user")
    origins = args.origin or ["http://localhost:8501", "http://127.0.0.1:8501"]
    for origin in origins:
        parsed = urlparse(origin)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.path not in {"", "/"}:
            parser.error("--origin phải là HTTP(S) origin, không chứa đường dẫn")
    session = requests.Session()
    base = args.url.rstrip("/") + "/api/v1"

    def call(method, path, **kwargs):
        response = session.request(method, base + path, timeout=30, allow_redirects=False, **kwargs)
        if response.status_code >= 300:
            raise RuntimeError(f"Superset API: HTTP {response.status_code} khi cấu hình embedding")
        return response.json()

    token = call("POST", "/security/login", json={"username": args.user,
                 "password": os.getenv("SUPERSET_PASSWORD") or getpass.getpass("Superset password: "),
                 "provider": "db", "refresh": True})["access_token"]
    session.headers.update({"Authorization": f"Bearer {token}", "Referer": args.url.rstrip("/") + "/"})
    session.headers["X-CSRFToken"] = call("GET", "/security/csrf_token/")["result"]
    for slug in ("phongtro-market", "phongtro-affordability", "phongtro-quality"):
        existing = session.get(base + f"/dashboard/{slug}/embedded", timeout=20, allow_redirects=False)
        if existing.status_code not in {200, 404}:
            raise RuntimeError(f"Không đọc được cấu hình Embed: HTTP {existing.status_code}")
        allowed = existing.json().get("result", {}).get("allowed_domains", []) if existing.status_code == 200 else []
        config = call("POST", f"/dashboard/{slug}/embedded", json={"allowed_domains": sorted(set(allowed + origins))})
        print(f"{slug}: embedded UUID {config['result']['uuid']}")


if __name__ == "__main__":
    main()
