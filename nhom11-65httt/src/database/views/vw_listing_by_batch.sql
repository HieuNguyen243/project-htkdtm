-- Keep each successful snapshot available for historical batch selection.
CREATE OR REPLACE VIEW analytics.vw_listing_by_batch AS
SELECT s.*, l.source_name, l.source_record_key, l.first_seen_at,
       b.data_origin, b.dataset_version, b.imported_at
FROM core.listing_snapshot s
JOIN core.listing l ON l.listing_id = s.listing_id
JOIN audit.ingest_batch b ON b.batch_id = s.batch_id
WHERE b.import_status = 'succeeded'
  AND s.record_status = 'accepted' AND s.is_representative = TRUE;
COMMENT ON VIEW analytics.vw_listing_by_batch IS
'Successful representative listings per batch; embed guest RLS always selects one batch_id.';
GRANT SELECT ON analytics.vw_listing_by_batch TO bi_reader;
