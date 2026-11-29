BEGIN;

-- Create roles
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'bi_importer'
    ) THEN
        CREATE ROLE bi_importer LOGIN;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'bi_reader'
    ) THEN
        CREATE ROLE bi_reader LOGIN;
    END IF;
END
$$;

GRANT CONNECT ON DATABASE postgres
TO bi_importer, bi_reader;

-- Protect internal schemas
REVOKE ALL ON SCHEMA raw, core, audit, analytics
FROM PUBLIC, anon, authenticated;

-- Importer permissions
GRANT USAGE ON SCHEMA raw, core, audit
TO bi_importer;

GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA raw, core, audit
TO bi_importer;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA raw, core, audit
TO bi_importer;

ALTER DEFAULT PRIVILEGES
IN SCHEMA raw, core, audit
GRANT SELECT, INSERT, UPDATE ON TABLES
TO bi_importer;

ALTER DEFAULT PRIVILEGES
IN SCHEMA raw, core, audit
GRANT USAGE, SELECT ON SEQUENCES
TO bi_importer;

-- BI Reader permissions
GRANT USAGE ON SCHEMA analytics
TO bi_reader;

GRANT SELECT
ON ALL TABLES IN SCHEMA analytics
TO bi_reader;

ALTER DEFAULT PRIVILEGES
IN SCHEMA analytics
GRANT SELECT ON TABLES
TO bi_reader;

ALTER ROLE bi_reader
SET default_transaction_read_only = on;

COMMIT;
