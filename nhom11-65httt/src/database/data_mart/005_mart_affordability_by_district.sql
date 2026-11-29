CREATE OR REPLACE VIEW analytics.mart_affordability_by_district AS

WITH stats AS (
    SELECT
        district,
        price_basis,

        COUNT(*) AS total_listings,

        COUNT(*) FILTER (
            WHERE rent_vnd_month > 0
        ) AS valid_price_count,

        COUNT(*) FILTER (
            WHERE rent_vnd_month > 0
            AND rent_vnd_month <= 2000000
        ) AS under_2m_count,

        COUNT(*) FILTER (
            WHERE rent_vnd_month > 0
            AND rent_vnd_month <= 3000000
        ) AS under_3m_count,

        COUNT(*) FILTER (
            WHERE rent_vnd_month > 0
            AND rent_vnd_month <= 4000000
        ) AS under_4m_count,

        COUNT(*) FILTER (
            WHERE rent_vnd_month > 0
            AND rent_vnd_month <= 5000000
        ) AS under_5m_count,

        COUNT(*) FILTER (
            WHERE deposit_vnd IS NOT NULL
            OR deposit_months IS NOT NULL
        ) AS listings_with_deposit_count

    FROM analytics.mart_listings

    GROUP BY district, price_basis
)

SELECT
    *,

    ROUND(
        100.0 * under_2m_count
        / NULLIF(valid_price_count, 0), 2
    ) AS under_2m_pct,

    ROUND(
        100.0 * under_3m_count
        / NULLIF(valid_price_count, 0), 2
    ) AS under_3m_pct,

    ROUND(
        100.0 * under_4m_count
        / NULLIF(valid_price_count, 0), 2
    ) AS under_4m_pct,

    ROUND(
        100.0 * under_5m_count
        / NULLIF(valid_price_count, 0), 2
    ) AS under_5m_pct,

    ROUND(
        100.0 * listings_with_deposit_count
        / NULLIF(total_listings, 0), 2
    ) AS listings_with_deposit_pct

FROM stats;

GRANT SELECT ON
    analytics.mart_affordability_by_district
TO bi_reader;
