CREATE OR REPLACE VIEW analytics.mart_listings AS
SELECT
    listing_id,
    public_code,
    source_name,
    source_url,
    title,
    description_clean,
    room_type,
    area_m2,
    rent_vnd_month,
    price_basis,
    deposit_vnd,
    deposit_months,
    fees_json,
    amenities_json,
    district,
    ward,
    address_clean,
    latitude,
    longitude,
    geo_confidence,
    max_occupants,
    available_rooms,
    duplicate_status,
    quality_flags_json,
    posted_date,
    collected_at,
    listing_status,
    dataset_version,
    data_origin,

    CASE
        WHEN price_basis = 'room'
            AND area_m2 > 0
            AND rent_vnd_month > 0
        THEN rent_vnd_month::numeric / area_m2
        ELSE NULL
    END AS rent_per_m2,

    fees_json->'electricity'->>'amount'
        AS elec_amount,

    fees_json->'water'->>'amount'
        AS water_amount,

    fees_json->'parking'->>'status'
        AS parking_status,

    (
        SELECT COUNT(*)
        FROM jsonb_each(fees_json) AS f
        WHERE f.value->>'status'
            IN ('known', 'free', 'included')
    ) AS known_fee_count,

    (
        SELECT COUNT(*)
        FROM jsonb_each(amenities_json) AS a
        WHERE a.value = 'true'::jsonb
    ) AS known_amenity_count,

    content_hash,
    duplicate_group_id,
    expires_on,
    is_representative,
    posted_at,
    raw_ref,
    record_status,
    run_id,
    source_record_key
,

    CASE
        WHEN NOT EXISTS (
            SELECT 1
            FROM jsonb_each(amenities_json) AS a
            WHERE a.value IN (
                'true'::jsonb,
                'false'::jsonb
            )
        )
        THEN 1
        ELSE 0
    END AS missing_amenities_info

FROM analytics.vw_listing_current
WHERE data_origin = 'real';

GRANT SELECT ON analytics.mart_listings
TO bi_reader;
