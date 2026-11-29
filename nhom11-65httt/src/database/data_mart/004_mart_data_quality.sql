CREATE OR REPLACE VIEW analytics.mart_data_quality AS
WITH quality AS (
    SELECT
        COUNT(*) AS total_records,

        COUNT(*) FILTER (
            WHERE posted_date IS NULL
        ) AS missing_posted_count,

        COUNT(*) FILTER (
            WHERE area_m2 IS NULL OR area_m2 <= 0
        ) AS missing_area_count,

        COUNT(*) FILTER (
            WHERE deposit_vnd IS NULL
              AND deposit_months IS NULL
        ) AS missing_deposit_count,

        COUNT(*) FILTER (
            WHERE known_fee_count = 0
        ) AS missing_fees_count,

        COUNT(*) FILTER (
            WHERE known_amenity_count = 0
        ) AS no_confirmed_amenities_count,

        COUNT(*) FILTER (
            WHERE ward IS NULL OR BTRIM(ward) = ''
        ) AS missing_ward_count,

        COUNT(*) FILTER (
            WHERE geo_confidence IN (
                'area_only', 'unknown'
            )
        ) AS area_only_geo_count,

        COUNT(*) FILTER (
            WHERE quality_flags_json
                ? 'POSSIBLE_DUPLICATE'
        ) AS possible_duplicate_count

    FROM analytics.mart_listings
)
SELECT
    *,

    ROUND(
        100.0 * missing_posted_count
        / NULLIF(total_records, 0), 2
    ) AS missing_posted_pct,

    ROUND(
        100.0 * missing_area_count
        / NULLIF(total_records, 0), 2
    ) AS missing_area_pct,

    ROUND(
        100.0 * missing_deposit_count
        / NULLIF(total_records, 0), 2
    ) AS missing_deposit_pct,

    ROUND(
        100.0 * missing_fees_count
        / NULLIF(total_records, 0), 2
    ) AS missing_fees_pct,

    ROUND(
        100.0 * area_only_geo_count
        / NULLIF(total_records, 0), 2
    ) AS area_only_geo_pct,

    ROUND(
        100.0 * possible_duplicate_count
        / NULLIF(total_records, 0), 2
    ) AS possible_duplicate_pct
,

    (
        SELECT COUNT(*)
        FROM analytics.mart_listings
        WHERE missing_amenities_info = 1
    ) AS missing_amenities_count,

    ROUND(
        100.0 * (
            SELECT COUNT(*)
            FROM analytics.mart_listings
            WHERE missing_amenities_info = 1
        ) / NULLIF(total_records, 0),
        2
    ) AS missing_amenities_pct

FROM quality;

GRANT SELECT ON analytics.mart_data_quality
TO bi_reader;
