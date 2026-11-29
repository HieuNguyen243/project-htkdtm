BEGIN;

DO $$
DECLARE
    t RECORD;
BEGIN
    FOR t IN
        SELECT schemaname, tablename
        FROM pg_tables
        WHERE (schemaname, tablename) IN (
            ('audit', 'ingest_batch'),
            ('audit', 'import_issue'),
            ('raw', 'staging_listing'),
            ('core', 'listing'),
            ('core', 'listing_snapshot')
        )
    LOOP
        EXECUTE format(
            'ALTER TABLE %I.%I ENABLE ROW LEVEL SECURITY',
            t.schemaname, t.tablename
        );

        EXECUTE format(
            'DROP POLICY IF EXISTS bi_importer_select ON %I.%I',
            t.schemaname, t.tablename
        );

        EXECUTE format(
            'DROP POLICY IF EXISTS bi_importer_insert ON %I.%I',
            t.schemaname, t.tablename
        );

        EXECUTE format(
            'DROP POLICY IF EXISTS bi_importer_update ON %I.%I',
            t.schemaname, t.tablename
        );

        EXECUTE format(
            'CREATE POLICY bi_importer_select ON %I.%I
             FOR SELECT TO bi_importer USING (true)',
            t.schemaname, t.tablename
        );

        EXECUTE format(
            'CREATE POLICY bi_importer_insert ON %I.%I
             FOR INSERT TO bi_importer WITH CHECK (true)',
            t.schemaname, t.tablename
        );

        EXECUTE format(
            'CREATE POLICY bi_importer_update ON %I.%I
             FOR UPDATE TO bi_importer
             USING (true) WITH CHECK (true)',
            t.schemaname, t.tablename
        );
    END LOOP;
END $$;

COMMIT;
