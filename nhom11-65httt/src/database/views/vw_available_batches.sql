-- Run as the shared postgres admin.
CREATE OR REPLACE VIEW analytics.vw_available_batches
WITH (security_barrier = true, security_invoker = false) AS
SELECT b.batch_id, b.batch_no, b.label, b.data_origin, b.dataset_version,
       b.publication_from, b.publication_through,
       b.collection_started_at, b.collection_finished_at,
       b.raw_in_scope_count, b.raw_excluded_count, b.coverage_note,
       b.published_at, b.imported_at, b.checksum, b.raw_checksum
FROM audit.ingest_batch b
WHERE b.data_origin = 'real'
  AND b.import_status = 'succeeded'
  AND b.published_at IS NOT NULL
  AND b.batch_no IS NOT NULL
  AND EXISTS (
      SELECT 1 FROM core.listing_snapshot s
      WHERE s.batch_id = b.batch_id
        AND s.record_status = 'accepted'
        AND s.is_representative = TRUE
  );

COMMENT ON VIEW analytics.vw_available_batches IS
'Published real batches with clean data. Select the latest with ORDER BY batch_no DESC, not MAX(batch_id).';
