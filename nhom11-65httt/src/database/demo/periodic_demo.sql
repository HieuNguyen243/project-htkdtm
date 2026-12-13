-- Isolated demonstration data; never replace real core/raw/audit records.
CREATE SCHEMA IF NOT EXISTS demo;
CREATE TABLE IF NOT EXISTS demo.periodic_observation (
    scenario_id TEXT NOT NULL,
    period_id TEXT NOT NULL,
    period_kind TEXT NOT NULL CHECK (period_kind IN ('week', 'month')),
    snapshot_at TIMESTAMPTZ NOT NULL,
    period_label TEXT NOT NULL,
    is_partial BOOLEAN NOT NULL,
    listing_id TEXT NOT NULL,
    data_origin TEXT NOT NULL DEFAULT 'synthetic' CHECK (data_origin = 'synthetic'),
    record_json JSONB NOT NULL,
    PRIMARY KEY (scenario_id, period_id, listing_id)
);

CREATE OR REPLACE VIEW analytics.vw_periodic_demo AS
WITH observations AS (
    SELECT scenario_id, period_id, period_kind, snapshot_at, period_label, is_partial,
           listing_id, data_origin,
           record_json->>'simulation_scenario' AS dataset_version,
           record_json->>'source_name' AS source_name,
           record_json->>'district' AS district,
           record_json->>'ward' AS ward,
           record_json->>'room_type' AS room_type,
           record_json->>'price_basis' AS price_basis,
           record_json->>'title' AS title,
           record_json->>'duplicate_status' AS duplicate_status,
           record_json->>'geo_confidence' AS geo_confidence,
           record_json->>'address_clean' AS address_clean,
           NULLIF(record_json->>'rent_vnd_month', '')::bigint AS rent_vnd_month,
           NULLIF(record_json->>'area_m2', '')::numeric AS area_m2,
           NULLIF(record_json->>'deposit_vnd', '')::bigint AS deposit_vnd,
           NULLIF(record_json->>'deposit_months', '')::numeric AS deposit_months,
           NULLIF(record_json->>'collected_at', '')::timestamptz AS collected_at,
           COALESCE(NULLIF(record_json->>'fees_json', '')::jsonb, '{}'::jsonb) AS fees_json,
           COALESCE(NULLIF(record_json->>'quality_flags_json', '')::jsonb, '[]'::jsonb) AS quality_flags_json
    FROM demo.periodic_observation
)
SELECT o.*,
       CASE WHEN rent_vnd_month > 0 AND price_basis IN ('room', 'person') THEN 1 ELSE 0 END AS valid_price,
       CASE WHEN rent_vnd_month > 0 AND area_m2 > 0 AND price_basis = 'room'
            THEN rent_vnd_month::numeric / area_m2 END AS rent_per_m2,
       CASE WHEN rent_vnd_month IS NULL THEN 'missing'
            WHEN rent_vnd_month < 2000000 THEN 'under_2m'
            WHEN rent_vnd_month < 3000000 THEN '2m_to_under_3m'
            WHEN rent_vnd_month < 4000000 THEN '3m_to_under_4m'
            WHEN rent_vnd_month < 5000000 THEN '4m_to_under_5m' ELSE '5m_and_above' END AS price_range,
       CASE WHEN rent_vnd_month <= 2000000 THEN 1 ELSE 0 END AS affordable_2m,
       CASE WHEN rent_vnd_month <= 3000000 THEN 1 ELSE 0 END AS affordable_3m,
       CASE WHEN rent_vnd_month <= 4000000 THEN 1 ELSE 0 END AS affordable_4m,
       CASE WHEN rent_vnd_month <= 5000000 THEN 1 ELSE 0 END AS affordable_5m,
       CASE WHEN rent_vnd_month IS NULL THEN 1 ELSE 0 END AS missing_price,
       CASE WHEN area_m2 IS NULL THEN 1 ELSE 0 END AS missing_area,
       CASE WHEN address_clean IS NULL OR trim(address_clean) = '' THEN 1 ELSE 0 END AS missing_address,
       CASE WHEN district IS NULL OR trim(district) = '' THEN 1 ELSE 0 END AS missing_district,
       CASE WHEN NOT EXISTS (SELECT 1 FROM jsonb_each(fees_json) fee
                            WHERE fee.value->>'status' IN ('known', 'free', 'included'))
            THEN 1 ELSE 0 END AS missing_fee_info,
       CASE WHEN duplicate_status = 'suspected' THEN 1 ELSE 0 END AS suspected_duplicate
FROM observations o;

COMMENT ON VIEW analytics.vw_periodic_demo IS
'SIMULATION ONLY: weekly snapshots and last available monthly snapshots; not actual historical crawls.';

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bi_reader') THEN
        GRANT USAGE ON SCHEMA demo TO bi_reader;
        GRANT SELECT ON analytics.vw_periodic_demo TO bi_reader;
    END IF;
END $$;
