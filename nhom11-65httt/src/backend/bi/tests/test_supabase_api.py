from pathlib import Path

import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
config = dotenv_values(ROOT / ".env.api")

url = config.get("SUPABASE_URL")
key = config.get("SUPABASE_ANON_KEY")

if not url or not key:
    raise RuntimeError("Missing Supabase API configuration")

headers = {
    "apikey": key,
    "Authorization": f"Bearer {key}",
    "Accept": "application/json"
}

expected = {
    "mart_listings": 672,
    "mart_market_summary": 17,
    "mart_affordability": 1,
    "mart_data_quality": 1,
    "mart_affordability_by_district": 6,
    "mart_data_quality_by_source": 3
}

passed = 0

for name, expected_count in expected.items():
    response = requests.get(
        f"{url.rstrip('/')}/rest/v1/{name}",
        headers=headers,
        params={
            "select": "*",
            "limit": 1000
        },
        timeout=30
    )

    print(f"\n{name}")
    print("HTTP status:", response.status_code)

    if response.status_code == 200:
        rows = response.json()
        print("Actual rows:", len(rows))
        print("Expected rows:", expected_count)

        if len(rows) == expected_count:
            print("PASS")
            passed += 1
        else:
            print("FAIL: Unexpected row count")
    else:
        print("FAIL: API access unavailable")
        print(response.text[:300])

print(f"\nAPI TEST RESULT: {passed}/{len(expected)}")

if passed != len(expected):
    raise SystemExit(1)

print("ALL SUPABASE API TESTS PASSED")
