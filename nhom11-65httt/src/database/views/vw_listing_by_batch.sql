-- Keep historical snapshots only for published real batches.
CREATE OR REPLACE VIEW analytics.vw_listing_by_batch
WITH (security_barrier = true, security_invoker = false) AS
SELECT s.*, l.source_name, l.source_record_key, l.first_seen_at,
       b.data_origin, b.dataset_version, b.imported_at,
       b.batch_no, b.label AS batch_label, b.published_at,
       b.publication_from, b.publication_through
FROM core.listing_snapshot s
JOIN core.listing l ON l.listing_id = s.listing_id
JOIN analytics.vw_available_batches b ON b.batch_id = s.batch_id
WHERE s.record_status = 'accepted' AND s.is_representative = TRUE;
COMMENT ON VIEW analytics.vw_listing_by_batch IS
'One accepted representative listing per published real batch. Guest RLS must still select one batch_id.';
