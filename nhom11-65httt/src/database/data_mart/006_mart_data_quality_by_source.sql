CREATE OR REPLACE VIEW analytics.mart_data_quality_by_source AS

WITH stats AS (
    SELECT
        source_name,

        COUNT(*) AS total_records,

        COUNT(*) FILTER (
            WHERE ward IS NULL OR BTRIM(ward) = ''
        ) AS missing_ward_count,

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
            WHERE amenities_json IS NULL
            OR amenities_json = '{}'::jsonb
        ) AS empty_amenities_count,

        COUNT(*) FILTER (
            WHERE known_amenity_count = 0
        ) AS no_confirmed_amenities_count,

        COUNT(*) FILTER (
            WHERE duplicate_status = 'suspected'
        ) AS suspected_duplicate_count,

        COUNT(*) FILTER (
            WHERE geo_confidence = 'area_only'
        ) AS area_only_geo_count

    FROM analytics.mart_listings

    GROUP BY source_name
)

SELECT
    *,

    ROUND(
        100.0 * missing_ward_count
        / NULLIF(total_records, 0), 2
    ) AS missing_ward_pct,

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
        100.0 * empty_amenities_count
        / NULLIF(total_records, 0), 2
    ) AS empty_amenities_pct,

    ROUND(
        100.0 * no_confirmed_amenities_count
        / NULLIF(total_records, 0), 2
    ) AS no_confirmed_amenities_pct,

    ROUND(
        100.0 * suspected_duplicate_count
        / NULLIF(total_records, 0), 2
    ) AS suspected_duplicate_pct,

    ROUND(
        100.0 * area_only_geo_count
        / NULLIF(total_records, 0), 2
    ) AS area_only_geo_pct
,

    (
        SELECT COUNT(*)
        FROM analytics.mart_listings m
        WHERE m.source_name = stats.source_name
        AND m.missing_amenities_info = 1
    ) AS missing_amenities_count,

    ROUND(
        100.0 * (
            SELECT COUNT(*)
            FROM analytics.mart_listings m
            WHERE m.source_name = stats.source_name
            AND m.missing_amenities_info = 1
        ) / NULLIF(total_records, 0),
        2
    ) AS missing_amenities_pct

FROM stats;

GRANT SELECT ON
    analytics.mart_data_quality_by_source
TO bi_reader;
