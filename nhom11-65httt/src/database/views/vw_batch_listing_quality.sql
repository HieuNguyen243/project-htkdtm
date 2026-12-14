CREATE OR REPLACE VIEW analytics.vw_batch_listing_quality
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
    collected_at,
    rent_vnd_month,
    area_m2,
    geo_confidence,
    duplicate_status,
    quality_flags_json,

    CASE
        WHEN rent_vnd_month IS NULL
        THEN 1 ELSE 0
    END AS missing_price,

    CASE
        WHEN area_m2 IS NULL
        THEN 1 ELSE 0
    END AS missing_area,

    CASE
        WHEN district IS NULL
        OR TRIM(district) = ''
        THEN 1 ELSE 0
    END AS missing_district,

    CASE
        WHEN address_clean IS NULL
        OR TRIM(address_clean) = ''
        THEN 1 ELSE 0
    END AS missing_address,

    CASE
        WHEN latitude IS NOT NULL
        AND longitude IS NOT NULL
        THEN 1 ELSE 0
    END AS has_coordinates,

    CASE
        WHEN NOT EXISTS (
            SELECT 1
            FROM jsonb_each(fees_json) AS fee
            WHERE fee.value->>'status'
                IN ('known', 'free', 'included')
        )
        THEN 1
        ELSE 0
    END AS missing_fee_info,

    CASE
        WHEN duplicate_status = 'suspected'
        THEN 1 ELSE 0
    END AS suspected_duplicate,

    JSONB_ARRAY_LENGTH(
        quality_flags_json
    ) AS quality_flag_count,

    ROUND(
        EXTRACT(
            EPOCH FROM (NOW() - collected_at)
        ) / 3600,
        2
    ) AS freshness_hours,

    CASE geo_confidence
        WHEN 'confirmed' THEN 'Xác định chính xác'
        WHEN 'approximate' THEN 'Vị trí gần đúng'
        WHEN 'area_only' THEN 'Chỉ xác định khu vực'
        ELSE 'Chưa rõ'
    END AS geo_confidence_label,

    CASE geo_confidence
        WHEN 'confirmed' THEN 1
        WHEN 'approximate' THEN 2
        WHEN 'area_only' THEN 3
        ELSE 4
    END AS geo_confidence_order,

    NOW() AS freshness_measured_at,
    batch_no,
    batch_label,
    published_at,
    publication_from,
    publication_through

FROM analytics.vw_listing_by_batch;


COMMENT ON VIEW analytics.vw_batch_listing_quality IS
'Q / D3: all price bases among published clean listings; suspected means duplicate_status=suspected. Freshness is hours since collection, measured at freshness_measured_at.';
