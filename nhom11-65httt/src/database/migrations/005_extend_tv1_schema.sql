BEGIN;

ALTER TABLE core.listing_snapshot
ADD COLUMN IF NOT EXISTS public_code TEXT;

ALTER TABLE core.listing_snapshot
ADD COLUMN IF NOT EXISTS available_rooms INTEGER;

COMMENT ON COLUMN core.listing_snapshot.public_code
IS 'Ma tin dang cong khai tu TV1';

COMMENT ON COLUMN core.listing_snapshot.available_rooms
IS 'So phong con trong theo du lieu nguon';

COMMIT;
