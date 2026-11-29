BEGIN;

CREATE OR REPLACE VIEW public.mart_listings AS
SELECT *
FROM analytics.mart_listings;

CREATE OR REPLACE VIEW
    public.mart_affordability_by_district AS
SELECT *
FROM analytics.mart_affordability_by_district;

CREATE OR REPLACE VIEW
    public.mart_data_quality_by_source AS
SELECT *
FROM analytics.mart_data_quality_by_source;

REVOKE ALL ON
    public.mart_listings,
    public.mart_affordability_by_district,
    public.mart_data_quality_by_source
FROM PUBLIC, anon, authenticated;

NOTIFY pgrst, 'reload schema';

COMMIT;
