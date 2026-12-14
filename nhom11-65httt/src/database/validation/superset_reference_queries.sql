-- Read-only reconciliation queries for the Superset handover.
-- Replace batch_202612_02_real consistently to check another published batch.
-- Native filters belong in the WHERE of P/A/Q BEFORE aggregation.
-- Do not apply district/source_name/room_type filters to B.

-- Readiness: six private views accessible by the shared admin connection.
SELECT c.relname AS view_name,
       has_table_privilege(current_user, c.oid, 'SELECT') AS can_select
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'analytics' AND c.relkind = 'v'
  AND c.relname IN ('vw_available_batches', 'vw_listing_by_batch',
      'vw_batch_market_price', 'vw_batch_affordability',
      'vw_batch_listing_quality', 'vw_import_batch_quality')
ORDER BY c.relname;

SELECT batch_id, batch_no, label, dataset_version, published_at
FROM analytics.vw_available_batches ORDER BY batch_no DESC;

-- D1.01-06: count all room listings, valid-price sample, median/percentiles.
SELECT COUNT(DISTINCT listing_id) AS listing_count,
       SUM(valid_price) AS valid_price_count,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month) AS median_rent,
       PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY rent_vnd_month) AS p25_rent,
       PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY rent_vnd_month) AS p75_rent,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_per_m2) AS median_rent_per_m2,
       SUM(valid_rent_per_m2) AS rent_per_m2_sample
FROM analytics.vw_batch_market_price
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real' AND price_basis = 'room';

-- D1.07 / D1.09: each district's median, not an average of district medians.
SELECT district, COUNT(DISTINCT listing_id) AS listing_count,
       SUM(valid_price) AS valid_price_count,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_vnd_month) AS median_rent,
       SUM(valid_rent_per_m2) AS rent_per_m2_sample,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY rent_per_m2) AS median_rent_per_m2
FROM analytics.vw_batch_market_price
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real' AND price_basis = 'room'
GROUP BY district ORDER BY district;

-- D1.08: valid prices only, explicit numeric order for Vietnamese band labels.
SELECT price_range, price_range_label, price_range_order,
       COUNT(DISTINCT listing_id) AS listing_count
FROM analytics.vw_batch_market_price
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real'
  AND price_basis = 'room' AND valid_price = 1
GROUP BY price_range, price_range_label, price_range_order ORDER BY price_range_order;

-- D1.10: display grain remains one listing in the selected batch.
SELECT listing_id, district, room_type, rent_vnd_month, area_m2, rent_per_m2, source_name
FROM analytics.vw_batch_market_price
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real' AND price_basis = 'room'
ORDER BY listing_id;

-- D2.01-07: all ratios below are 0-1; format as percent once in Superset.
SELECT COUNT(DISTINCT listing_id) AS listing_count,
       SUM(valid_price) AS valid_price_count,
       COUNT(*) FILTER (WHERE rent_vnd_month IS NULL) AS missing_price_count,
       1.0 * SUM(valid_price) / NULLIF(COUNT(*), 0) AS price_coverage,
       SUM(affordable_2m) AS budget_count_2,
       SUM(affordable_3m) AS budget_count_3,
       SUM(affordable_4m) AS budget_count_4,
       SUM(affordable_5m) AS budget_count_5,
       1.0 * SUM(affordable_2m) / NULLIF(SUM(valid_price), 0) AS budget_rate_2,
       1.0 * SUM(affordable_3m) / NULLIF(SUM(valid_price), 0) AS budget_rate_3,
       1.0 * SUM(affordable_4m) / NULLIF(SUM(valid_price), 0) AS budget_rate_4,
       1.0 * SUM(affordable_5m) / NULLIF(SUM(valid_price), 0) AS budget_rate_5
FROM analytics.vw_batch_affordability
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real' AND price_basis = 'room';

-- D2.08: exclude unknown prices; NULL must not be labelled over-budget.
SELECT affordable_3m, affordable_3m_label, affordable_3m_order,
       COUNT(DISTINCT listing_id) AS listing_count
FROM analytics.vw_batch_affordability
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real'
  AND price_basis = 'room' AND valid_price = 1
GROUP BY affordable_3m, affordable_3m_label, affordable_3m_order ORDER BY affordable_3m_order;

-- D2.09: each district uses its own valid-price denominator.
SELECT district, SUM(valid_price) AS valid_price_count,
       SUM(affordable_3m) AS budget_count_3,
       1.0 * SUM(affordable_3m) / NULLIF(SUM(valid_price), 0) AS budget_rate_3
FROM analytics.vw_batch_affordability
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real' AND price_basis = 'room'
GROUP BY district ORDER BY district;

-- D2.10: rent only. Deposit is a separate value and missing deposits stay NULL.
SELECT listing_id, district, room_type, rent_vnd_month, area_m2,
       deposit_vnd, deposit_months, cost_scope
FROM analytics.vw_batch_affordability
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real'
  AND price_basis = 'room' AND affordable_3m = 1
ORDER BY listing_id;

-- D3.01-03 / D3.06: no price_basis filter; flags are defined on clean data.
SELECT COUNT(DISTINCT listing_id) AS listing_count,
       SUM(missing_price) AS missing_price_count,
       SUM(suspected_duplicate) AS suspected_duplicate_count,
       SUM(missing_area) AS missing_area_count,
       SUM(missing_fee_info) AS missing_fee_info_count,
       AVG(missing_price) AS missing_price_rate,
       AVG(missing_area) AS missing_area_rate,
       AVG(missing_address) AS missing_address_rate,
       AVG(missing_district) AS missing_district_rate,
       AVG(missing_fee_info) AS missing_fee_info_rate
FROM analytics.vw_batch_listing_quality
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real';

-- D3.07: label includes NULL and unknown geo confidence.
SELECT geo_confidence_label, geo_confidence_order, COUNT(DISTINCT listing_id) AS listing_count
FROM analytics.vw_batch_listing_quality
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real'
GROUP BY geo_confidence_label, geo_confidence_order ORDER BY geo_confidence_order;

-- D3.08: record the common measurement time; finite chart cache <= 300 seconds.
SELECT source_name, AVG(freshness_hours) AS average_age_hours,
       MAX(freshness_measured_at) AS measured_at, COUNT(*) AS sample_size
FROM analytics.vw_batch_listing_quality
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real'
GROUP BY source_name ORDER BY source_name;

-- D3.04-05 / D3.09-10: one row per batch, independent of native listing filters.
SELECT batch_id, batch_label, dataset_version, import_status, total_rows,
       accepted_rows, rejected_rows, acceptance_rate, acceptance_ratio,
       error_count, warning_count, imported_at, audit_scope_label
FROM analytics.vw_import_batch_quality
WHERE batch_id = 'batch_202612_02_real' AND data_origin = 'real';
