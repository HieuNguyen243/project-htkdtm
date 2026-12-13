"""A provider that cannot fall through into a different batch or remote mart."""
from ai.collection_batches import DEFAULT_ROOT, load_batch_records
from providers.supabase_provider import SupabaseProvider


class BatchProvider(SupabaseProvider):
    def __init__(self, batch, root=DEFAULT_ROOT):
        super().__init__(supabase_url="", supabase_anon_key="")
        self.batch = batch
        rows = load_batch_records(batch, root)
        self._cached_listings = {row["listing_id"]: self._normalize_listing_row(row) for row in rows}

    def get_status_summary(self):
        return {"source": self.batch["label"], "connection_mode": "real_batch", "is_supabase": False,
                "total_listings": len(self._cached_listings), "data_origin": "real", "batch_id": self.batch["id"]}
