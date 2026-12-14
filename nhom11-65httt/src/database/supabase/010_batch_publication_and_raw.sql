BEGIN;

ALTER TABLE audit.ingest_batch
    ADD COLUMN IF NOT EXISTS batch_no INTEGER,
    ADD COLUMN IF NOT EXISTS label TEXT,
    ADD COLUMN IF NOT EXISTS publication_from TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS publication_through TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS collection_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS collection_finished_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS raw_in_scope_count INTEGER,
    ADD COLUMN IF NOT EXISTS raw_excluded_count INTEGER,
    ADD COLUMN IF NOT EXISTS coverage_note TEXT,
    ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS raw_checksum TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'ingest_batch_batch_no_key'
          AND conrelid = 'audit.ingest_batch'::regclass
    ) THEN
        ALTER TABLE audit.ingest_batch
            ADD CONSTRAINT ingest_batch_batch_no_key UNIQUE (batch_no);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS raw.source_observation (
    observation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id TEXT NOT NULL REFERENCES audit.ingest_batch(batch_id),
    observation_key TEXT NOT NULL,
    listing_id TEXT,
    source_name TEXT,
    source_url TEXT,
    district TEXT,
    collected_at TIMESTAMPTZ,
    posted_at TIMESTAMPTZ,
    raw_data JSONB NOT NULL,
    eligibility_status TEXT NOT NULL,
    eligibility_basis TEXT,
    exclusion_reason TEXT,
    publication_evidence JSONB,
    source_html_sha256 TEXT,
    source_artifact TEXT,
    source_row_number INTEGER,
    payload_hash TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (batch_id, observation_key)
);

CREATE TABLE IF NOT EXISTS audit.crawl_source_run (
    run_id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL REFERENCES audit.ingest_batch(batch_id),
    source_name TEXT NOT NULL,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL,
    page_count INTEGER,
    detail_url_count INTEGER,
    eligible_count INTEGER,
    excluded_count INTEGER,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ingest_batch_publication
    ON audit.ingest_batch (published_at DESC NULLS LAST, batch_no DESC);
CREATE INDEX IF NOT EXISTS idx_listing_snapshot_batch_status
    ON core.listing_snapshot (batch_id, record_status, is_representative);
CREATE INDEX IF NOT EXISTS idx_listing_snapshot_batch_scope
    ON core.listing_snapshot (batch_id, district, listing_id);
CREATE INDEX IF NOT EXISTS idx_source_observation_batch_status
    ON raw.source_observation (batch_id, eligibility_status, observation_id);
CREATE INDEX IF NOT EXISTS idx_source_observation_source
    ON raw.source_observation (batch_id, source_name, district);
CREATE INDEX IF NOT EXISTS idx_crawl_source_run_scope
    ON audit.crawl_source_run (batch_id, source_name);

GRANT SELECT, INSERT, UPDATE ON raw.source_observation TO bi_importer;
GRANT USAGE, SELECT ON SEQUENCE raw.source_observation_observation_id_seq TO bi_importer;
GRANT SELECT, INSERT, UPDATE ON audit.crawl_source_run TO bi_importer;

CREATE OR REPLACE VIEW analytics.vw_available_batches AS
SELECT
    batch_id,
    batch_no,
    label,
    schema_version,
    dataset_version,
    data_origin,
    publication_from,
    publication_through,
    collection_started_at,
    collection_finished_at,
    raw_in_scope_count,
    raw_excluded_count,
    coverage_note,
    published_at,
    checksum,
    raw_checksum,
    accepted_rows,
    rejected_rows,
    total_rows
FROM audit.ingest_batch
WHERE data_origin = 'real'
  AND import_status = 'succeeded'
  AND published_at IS NOT NULL
  AND accepted_rows > 0
ORDER BY batch_no DESC NULLS LAST, published_at DESC;

CREATE OR REPLACE VIEW analytics.vw_listing_by_batch AS
SELECT
    s.*,
    l.source_name,
    l.source_record_key,
    l.first_seen_at,
    b.data_origin,
    b.dataset_version,
    b.imported_at
FROM core.listing_snapshot s
JOIN core.listing l ON l.listing_id = s.listing_id
JOIN audit.ingest_batch b ON b.batch_id = s.batch_id
WHERE b.data_origin = 'real'
  AND b.import_status = 'succeeded'
  AND b.published_at IS NOT NULL
  AND s.record_status = 'accepted'
  AND s.is_representative = TRUE;

CREATE OR REPLACE VIEW analytics.vw_raw_observation AS
SELECT
    o.observation_id,
    o.batch_id,
    o.observation_key,
    o.listing_id,
    o.source_name,
    o.source_url,
    o.district,
    o.collected_at,
    o.posted_at,
    o.raw_data,
    o.eligibility_status,
    o.eligibility_basis,
    o.exclusion_reason,
    o.publication_evidence,
    o.source_html_sha256,
    o.source_artifact,
    o.source_row_number,
    o.payload_hash,
    o.created_at,
    b.dataset_version,
    b.data_origin,
    b.published_at
FROM raw.source_observation o
JOIN audit.ingest_batch b ON b.batch_id = o.batch_id
WHERE b.data_origin = 'real'
  AND b.import_status = 'succeeded'
  AND b.published_at IS NOT NULL;

CREATE OR REPLACE VIEW analytics.vw_batch_market_price AS
SELECT * FROM analytics.vw_market_price;

CREATE OR REPLACE VIEW analytics.vw_batch_affordability AS
SELECT * FROM analytics.vw_affordability;

CREATE OR REPLACE VIEW analytics.vw_batch_listing_quality AS
SELECT * FROM analytics.vw_listing_quality;

GRANT SELECT ON analytics.vw_available_batches TO bi_reader;
GRANT SELECT ON analytics.vw_listing_by_batch TO bi_reader;
GRANT SELECT ON analytics.vw_raw_observation TO bi_reader;
GRANT SELECT ON analytics.vw_batch_market_price TO bi_reader;
GRANT SELECT ON analytics.vw_batch_affordability TO bi_reader;
GRANT SELECT ON analytics.vw_batch_listing_quality TO bi_reader;

COMMIT;
