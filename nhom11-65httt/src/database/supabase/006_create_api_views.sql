BEGIN;

CREATE OR REPLACE VIEW public.mart_listings AS
SELECT *
FROM analytics.mart_listings;

CREATE OR REPLACE VIEW public.mart_market_summary AS
SELECT *
FROM analytics.mart_market_summary;

CREATE OR REPLACE VIEW public.mart_affordability AS
SELECT *
FROM analytics.mart_affordability;

CREATE OR REPLACE VIEW public.mart_data_quality AS
SELECT *
FROM analytics.mart_data_quality;

REVOKE ALL ON
    public.mart_listings,
    public.mart_market_summary,
    public.mart_affordability,
    public.mart_data_quality
FROM PUBLIC, anon, authenticated;

NOTIFY pgrst, 'reload schema';

COMMIT;
