CREATE OR REPLACE VIEW analytics.vw_batch_market_price
WITH (security_barrier = true, security_invoker = false) AS

SELECT
    listing_id,
    batch_id,
    dataset_version,
    data_origin,
    source_name,
    district,
    ward,
    room_type,
    title,
    source_url,
    collected_at,
    listing_status,
    price_basis,
    rent_vnd_month,
    area_m2,

    CASE
        WHEN rent_vnd_month > 0
        AND price_basis IN ('room', 'person')
        THEN 1
        ELSE 0
    END AS valid_price,

    CASE
        WHEN price_basis = 'room'
        AND rent_vnd_month > 0
        AND area_m2 > 0

        THEN ROUND(
            rent_vnd_month::NUMERIC / area_m2,
            2
        )

        ELSE NULL
    END AS rent_per_m2,

    CASE
        WHEN rent_vnd_month IS NULL
            THEN 'missing'

        WHEN rent_vnd_month < 2000000
            THEN 'under_2m'

        WHEN rent_vnd_month < 3000000
            THEN '2m_to_under_3m'

        WHEN rent_vnd_month < 4000000
            THEN '3m_to_under_4m'

        WHEN rent_vnd_month < 5000000
            THEN '4m_to_under_5m'

        ELSE '5m_and_above'

    END AS price_range,

    CASE
        WHEN rent_vnd_month IS NULL THEN 'Chưa có giá'
        WHEN rent_vnd_month < 2000000 THEN 'Dưới 2 triệu'
        WHEN rent_vnd_month < 3000000 THEN '2 đến dưới 3 triệu'
        WHEN rent_vnd_month < 4000000 THEN '3 đến dưới 4 triệu'
        WHEN rent_vnd_month < 5000000 THEN '4 đến dưới 5 triệu'
        ELSE 'Từ 5 triệu'
    END AS price_range_label,

    CASE
        WHEN rent_vnd_month IS NULL THEN 6
        WHEN rent_vnd_month < 2000000 THEN 1
        WHEN rent_vnd_month < 3000000 THEN 2
        WHEN rent_vnd_month < 4000000 THEN 3
        WHEN rent_vnd_month < 5000000 THEN 4
        ELSE 5
    END AS price_range_order,

    CASE
        WHEN price_basis = 'room' AND rent_vnd_month > 0 AND area_m2 > 0
        THEN 1 ELSE 0
    END AS valid_rent_per_m2,

    batch_no,
    batch_label,
    published_at,
    publication_from,
    publication_through

FROM analytics.vw_listing_by_batch;


COMMENT ON VIEW analytics.vw_batch_market_price IS
'P / D1: listing-grain data from published real batches. Filter batch_id and price_basis=room in every chart; aggregate after native filters.';
