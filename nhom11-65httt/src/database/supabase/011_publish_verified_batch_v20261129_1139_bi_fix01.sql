BEGIN;

DO $$
DECLARE
    target_batch_id CONSTANT TEXT := 'v20261129_1139_bi_fix01';
    expected_rows CONSTANT BIGINT := 672;
    batch_origin TEXT;
    batch_status TEXT;
    batch_total INTEGER;
    batch_accepted INTEGER;
    batch_rejected INTEGER;
    assigned_batch_no INTEGER;
    snapshot_rows BIGINT;
    snapshot_listings BIGINT;
    eligible_rows BIGINT;
    visible_rows BIGINT;
    visible_listings BIGINT;
    published_batch_count BIGINT;
    affected_rows INTEGER;
BEGIN
    IF to_regclass('analytics.vw_available_batches') IS NULL
       OR to_regclass('analytics.vw_listing_by_batch') IS NULL THEN
        RAISE EXCEPTION
            'Run 010_batch_publication_and_raw.sql before publishing a batch';
    END IF;

    SELECT
        data_origin,
        import_status,
        total_rows,
        accepted_rows,
        rejected_rows,
        batch_no
    INTO
        batch_origin,
        batch_status,
        batch_total,
        batch_accepted,
        batch_rejected,
        assigned_batch_no
    FROM audit.ingest_batch
    WHERE batch_id = target_batch_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Batch % does not exist', target_batch_id;
    END IF;

    IF batch_origin <> 'real'
       OR batch_status <> 'succeeded'
       OR batch_total <> expected_rows
       OR batch_accepted <> expected_rows
       OR batch_rejected <> 0 THEN
        RAISE EXCEPTION
            'Batch % metadata does not match the verified 672-row real import',
            target_batch_id;
    END IF;

    IF assigned_batch_no IS NOT NULL AND assigned_batch_no <> 1 THEN
        RAISE EXCEPTION
            'Batch % already has batch_no %, expected 1',
            target_batch_id,
            assigned_batch_no;
    END IF;

    IF EXISTS (
        SELECT 1
        FROM audit.ingest_batch
        WHERE batch_no = 1
          AND batch_id <> target_batch_id
    ) THEN
        RAISE EXCEPTION 'batch_no 1 is already assigned to another batch';
    END IF;

    SELECT
        COUNT(*),
        COUNT(DISTINCT s.listing_id),
        COUNT(*) FILTER (
            WHERE s.record_status = 'accepted'
              AND s.is_representative IS TRUE
        )
    INTO snapshot_rows, snapshot_listings, eligible_rows
    FROM core.listing_snapshot AS s
    JOIN core.listing AS l
      ON l.listing_id = s.listing_id
    WHERE s.batch_id = target_batch_id;

    IF snapshot_rows <> expected_rows
       OR snapshot_listings <> expected_rows
       OR eligible_rows <> expected_rows THEN
        RAISE EXCEPTION
            'Batch % snapshot check failed: rows %, unique listings %, accepted representatives %',
            target_batch_id,
            snapshot_rows,
            snapshot_listings,
            eligible_rows;
    END IF;

    UPDATE audit.ingest_batch
    SET
        batch_no = COALESCE(batch_no, 1),
        label = COALESCE(NULLIF(label, ''), target_batch_id),
        published_at = COALESCE(published_at, NOW())
    WHERE batch_id = target_batch_id
      AND data_origin = 'real'
      AND import_status = 'succeeded'
      AND total_rows = expected_rows
      AND accepted_rows = expected_rows
      AND rejected_rows = 0;

    GET DIAGNOSTICS affected_rows = ROW_COUNT;
    IF affected_rows <> 1 THEN
        RAISE EXCEPTION
            'Expected to publish exactly one batch, updated % rows',
            affected_rows;
    END IF;

    SELECT COUNT(*), COUNT(DISTINCT listing_id)
    INTO visible_rows, visible_listings
    FROM analytics.vw_listing_by_batch
    WHERE batch_id = target_batch_id;

    SELECT COUNT(*)
    INTO published_batch_count
    FROM analytics.vw_available_batches
    WHERE batch_id = target_batch_id;

    IF visible_rows <> expected_rows
       OR visible_listings <> expected_rows
       OR published_batch_count <> 1 THEN
        RAISE EXCEPTION
            'Post-publication check failed: visible rows %, unique listings %, published batches %',
            visible_rows,
            visible_listings,
            published_batch_count;
    END IF;

    RAISE NOTICE
        'Published batch % with % verified listings',
        target_batch_id,
        visible_listings;
END
$$;

COMMIT;
