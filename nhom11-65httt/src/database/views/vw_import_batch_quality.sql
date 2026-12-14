CREATE OR REPLACE VIEW analytics.vw_import_batch_quality
WITH (security_barrier = true, security_invoker = false) AS

WITH issue_summary AS (

    SELECT
        batch_id,

        COUNT(*) AS total_issues,

        COUNT(*) FILTER (
            WHERE severity = 'error'
        ) AS error_count,

        COUNT(*) FILTER (
            WHERE severity = 'warning'
        ) AS warning_count

    FROM audit.import_issue

    GROUP BY batch_id
)

SELECT
    b.batch_id,
    b.schema_version,
    b.dataset_version,
    b.data_origin,
    b.export_mode,
    b.import_status,
    b.imported_at,
    b.total_rows,
    b.accepted_rows,
    b.rejected_rows,

    ROUND(
        100.0 * b.accepted_rows
        / NULLIF(b.total_rows, 0),
        2
    ) AS acceptance_rate,

    COALESCE(i.total_issues, 0)
        AS total_issues,

    COALESCE(i.error_count, 0)
        AS error_count,

    COALESCE(i.warning_count, 0)
        AS warning_count,

    b.batch_no,
    b.label AS batch_label,
    b.published_at,
    1.0 * b.accepted_rows / NULLIF(b.total_rows, 0) AS acceptance_ratio,
    'whole_batch'::TEXT AS audit_scope,
    'Toàn đợt – không theo bộ lọc khu vực/nguồn/loại phòng'::TEXT AS audit_scope_label

FROM audit.ingest_batch b

JOIN analytics.vw_available_batches available
    ON available.batch_id = b.batch_id

LEFT JOIN issue_summary i
    ON b.batch_id = i.batch_id;


COMMENT ON VIEW analytics.vw_import_batch_quality IS
'B / D3: exactly one row per published real batch, no join to listing grain. acceptance_rate is 0-100; acceptance_ratio is 0-1. Exclude this dataset from district/source/room filters.';
