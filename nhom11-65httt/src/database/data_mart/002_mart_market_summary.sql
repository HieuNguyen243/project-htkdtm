CREATE OR REPLACE VIEW analytics.mart_market_summary AS
SELECT
    district,
    room_type,
    price_basis,

    COUNT(*) AS listing_count,

    COUNT(rent_vnd_month) AS valid_price_count,

    MIN(rent_vnd_month) AS min_rent,

    ROUND(
        AVG(rent_vnd_month), 0
    ) AS avg_rent,

    PERCENTILE_CONT(0.25)
        WITHIN GROUP (
            ORDER BY rent_vnd_month
        ) AS p25_rent,

    PERCENTILE_CONT(0.5)
        WITHIN GROUP (
            ORDER BY rent_vnd_month
        ) AS median_rent,

    PERCENTILE_CONT(0.75)
        WITHIN GROUP (
            ORDER BY rent_vnd_month
        ) AS p75_rent,

    MAX(rent_vnd_month) AS max_rent,

    PERCENTILE_CONT(0.5)
        WITHIN GROUP (
            ORDER BY rent_per_m2
        ) AS median_rent_per_m2

FROM analytics.mart_listings

GROUP BY
    district,
    room_type,
    price_basis;

GRANT SELECT ON analytics.mart_market_summary
TO bi_reader;
