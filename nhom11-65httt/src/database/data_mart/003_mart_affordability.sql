CREATE OR REPLACE VIEW analytics.mart_affordability AS
SELECT
    COUNT(*) AS total_room_listings,

    COUNT(rent_vnd_month) AS valid_price_count,

    COUNT(*) FILTER (
        WHERE rent_vnd_month <= 2000000
    ) AS under_2m_count,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE rent_vnd_month <= 2000000
        ) / NULLIF(COUNT(rent_vnd_month), 0),
        2
    ) AS under_2m_pct,

    COUNT(*) FILTER (
        WHERE rent_vnd_month <= 3000000
    ) AS under_3m_count,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE rent_vnd_month <= 3000000
        ) / NULLIF(COUNT(rent_vnd_month), 0),
        2
    ) AS under_3m_pct,

    COUNT(*) FILTER (
        WHERE rent_vnd_month <= 4000000
    ) AS under_4m_count,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE rent_vnd_month <= 4000000
        ) / NULLIF(COUNT(rent_vnd_month), 0),
        2
    ) AS under_4m_pct,

    COUNT(*) FILTER (
        WHERE rent_vnd_month <= 5000000
    ) AS under_5m_count,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE rent_vnd_month <= 5000000
        ) / NULLIF(COUNT(rent_vnd_month), 0),
        2
    ) AS under_5m_pct,

    COUNT(*) FILTER (
        WHERE deposit_vnd IS NOT NULL
           OR deposit_months IS NOT NULL
    ) AS listings_with_deposit_count,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE deposit_vnd IS NOT NULL
               OR deposit_months IS NOT NULL
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS listings_with_deposit_pct

FROM analytics.mart_listings
WHERE price_basis = 'room';

GRANT SELECT ON analytics.mart_affordability
TO bi_reader;
