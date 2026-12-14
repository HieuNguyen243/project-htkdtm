CREATE OR REPLACE VIEW analytics.vw_batch_affordability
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
    price_basis,
    rent_vnd_month,
    area_m2,
    deposit_vnd,
    deposit_months,
    fees_json,
    collected_at,

    CASE
        WHEN rent_vnd_month > 0
        AND price_basis IN ('room', 'person')
        THEN 1
        ELSE 0
    END AS valid_price,

    CASE
        WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person')
        THEN CASE WHEN rent_vnd_month <= 2000000 THEN 1 ELSE 0 END
        ELSE NULL
    END AS affordable_2m,

    CASE
        WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person')
        THEN CASE WHEN rent_vnd_month <= 3000000 THEN 1 ELSE 0 END
        ELSE NULL
    END AS affordable_3m,

    CASE
        WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person')
        THEN CASE WHEN rent_vnd_month <= 4000000 THEN 1 ELSE 0 END
        ELSE NULL
    END AS affordable_4m,

    CASE
        WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person')
        THEN CASE WHEN rent_vnd_month <= 5000000 THEN 1 ELSE 0 END
        ELSE NULL
    END AS affordable_5m,

    'rent_only'::TEXT AS cost_scope,

    CASE
        WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person')
        THEN CASE WHEN rent_vnd_month <= 3000000
                  THEN 'Không quá 3 triệu' ELSE 'Trên 3 triệu' END
        ELSE 'Chưa có giá hợp lệ'
    END AS affordable_3m_label,

    CASE
        WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person')
        THEN CASE WHEN rent_vnd_month <= 3000000 THEN 1 ELSE 2 END
        ELSE 3
    END AS affordable_3m_order,

    batch_no,
    batch_label,
    published_at,
    publication_from,
    publication_through

FROM analytics.vw_listing_by_batch;


COMMENT ON VIEW analytics.vw_batch_affordability IS
'A / D2: rent_only, inclusive budget thresholds; invalid prices yield NULL flags. Filter batch_id and price_basis=room; rates divide by SUM(valid_price).';
