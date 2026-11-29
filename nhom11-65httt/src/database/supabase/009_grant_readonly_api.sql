-- Apply only after public data sharing approval.

BEGIN;

REVOKE ALL PRIVILEGES ON
    public.mart_listings,
    public.mart_market_summary,
    public.mart_affordability,
    public.mart_data_quality,
    public.mart_affordability_by_district,
    public.mart_data_quality_by_source
FROM PUBLIC, anon, authenticated;

GRANT USAGE ON SCHEMA public TO anon;

GRANT SELECT ON
    public.mart_listings,
    public.mart_market_summary,
    public.mart_affordability,
    public.mart_data_quality,
    public.mart_affordability_by_district,
    public.mart_data_quality_by_source
TO anon;

NOTIFY pgrst, 'reload schema';

COMMIT;
