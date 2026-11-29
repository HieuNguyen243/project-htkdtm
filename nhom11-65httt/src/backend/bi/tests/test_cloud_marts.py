import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1])
)

from cloud_database import fetch_mart


def main():

    listings = fetch_mart("mart_listings")
    market = fetch_mart("mart_market_summary")
    affordability = fetch_mart("mart_affordability")
    quality = fetch_mart("mart_data_quality")
    districts = fetch_mart("mart_affordability_by_district")
    sources = fetch_mart("mart_data_quality_by_source")

    assert len(listings) == 672
    assert len(market) == 17
    assert len(affordability) == 1
    assert len(quality) == 1
    assert len(sources) == 3

    assert len({
        r["listing_id"] for r in listings
    }) == 672

    assert all(
        r["data_origin"] == "real"
        for r in listings
    )

    assert sum(
        r["total_listings"] for r in districts
    ) == 672

    assert sum(
        r["total_records"] for r in sources
    ) == 672

    assert affordability[0]["total_room_listings"] == 650
    assert affordability[0]["under_3m_count"] == 217

    assert quality[0]["missing_amenities_count"] == 32
    assert quality[0]["missing_fees_count"] == 340

    print("PASS: Listings")
    print("PASS: Market summary")
    print("PASS: Affordability")
    print("PASS: Data quality")
    print("PASS: Affordability by district")
    print("PASS: Data quality by source")
    print("PASS: Unique listing IDs")
    print("PASS: Real data origin")

    print("\nALL CLOUD MART TESTS PASSED")


if __name__ == "__main__":
    main()
