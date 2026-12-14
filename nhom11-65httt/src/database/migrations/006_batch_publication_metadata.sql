-- Add publication metadata without publishing or changing existing batches.
-- Compatible with the metadata columns from the initial Supabase setup bundle.
BEGIN;

ALTER TABLE audit.ingest_batch
    ADD COLUMN IF NOT EXISTS batch_no INTEGER CHECK (batch_no > 0),
    ADD COLUMN IF NOT EXISTS label TEXT,
    ADD COLUMN IF NOT EXISTS publication_from TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS publication_through TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS collection_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS collection_finished_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS raw_in_scope_count INTEGER CHECK (raw_in_scope_count >= 0),
    ADD COLUMN IF NOT EXISTS raw_excluded_count INTEGER CHECK (raw_excluded_count >= 0),
    ADD COLUMN IF NOT EXISTS coverage_note TEXT,
    ADD COLUMN IF NOT EXISTS published_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS raw_checksum TEXT CHECK (raw_checksum ~ '^[0-9a-fA-F]{64}$');

CREATE UNIQUE INDEX IF NOT EXISTS uq_ingest_batch_no
    ON audit.ingest_batch(batch_no);

CREATE INDEX IF NOT EXISTS idx_published_real_batch
    ON audit.ingest_batch(batch_no DESC)
    WHERE data_origin = 'real'
      AND import_status = 'succeeded'
      AND published_at IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_snapshot_batch_filter
    ON core.listing_snapshot(batch_id, record_status, is_representative);
CREATE INDEX IF NOT EXISTS idx_snapshot_batch_district
    ON core.listing_snapshot(batch_id, district);

COMMENT ON COLUMN audit.ingest_batch.published_at IS
'Set by DB/ETL only after validating raw, snapshots, metadata and checksums; NULL hides the batch.';

COMMIT;
