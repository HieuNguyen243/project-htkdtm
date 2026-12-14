"""One CSV record per persistent local Chroma vector."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import json
from pathlib import Path

import numpy as np
from filelock import FileLock

from .collection_batches import DEFAULT_ROOT, batch_directory, load_batch_records, load_catalog, sha256

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
DEFAULT_STORE = DEFAULT_ROOT.parents[1] / ".runtime" / "chroma"
INDEX_VERSION = "csv-row-v1-window-mean"


class IndexUnavailable(RuntimeError):
    """An actionable error safe to show in the portal."""


class LocalEncoder:
    def __init__(self, model_name=DEFAULT_MODEL, revision=DEFAULT_REVISION, *, download=False):
        from sentence_transformers import SentenceTransformer

        try:
            self.model = SentenceTransformer(model_name, revision=revision, device="cpu",
                                             local_files_only=not download, trust_remote_code=False)
        except OSError:
            raise IndexUnavailable("Mô hình embedding chưa sẵn sàng trên máy chủ. Cần tải mô hình trước khi hỏi đáp.") from None

    def encode(self, documents):
        # Preserve one vector per row while covering rows longer than the model window.
        tokenizer = self.model.tokenizer
        window = self.model.max_seq_length - tokenizer.num_special_tokens_to_add() - 2
        windows, owners, weights = [], [], []
        for owner, text in enumerate(documents):
            tokens = tokenizer.encode(text, add_special_tokens=False, verbose=False)
            for offset in range(0, len(tokens), window):
                part = tokens[offset:offset + window]
                windows.append(tokenizer.decode(part, skip_special_tokens=True))
                owners.append(owner)
                weights.append(len(part))
        encoded = self.model.encode(windows, batch_size=32, show_progress_bar=False,
                                    convert_to_numpy=True, normalize_embeddings=False)
        vectors = np.zeros((len(documents), encoded.shape[1]), dtype=np.float32)
        for owner, weight, vector in zip(owners, weights, encoded):
            vectors[owner] += weight * vector
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        if not np.isfinite(vectors).all() or (norms == 0).any():
            raise ValueError("Invalid embedding")
        return vectors / norms


@lru_cache(maxsize=2)
def local_encoder(model_name, revision):
    return LocalEncoder(model_name, revision)


def load_chunks(root=DEFAULT_ROOT):
    """DictReader in load_batch_records consumes headers, including UTF-8 BOM."""
    chunks = []
    for batch in load_catalog(root):
        path = batch_directory(root, batch) / "listings.csv"
        checksum = sha256(path)
        rows = load_batch_records(batch, root)
        if sha256(path) != checksum:
            raise ValueError("CSV changed during load")
        for position, row in enumerate(rows, start=1):
            content = "\n".join(f"{key}: {value}" for key, value in row.items())
            key = f"{batch['id']}:{position}"
            chunks.append({
                "id": key,
                "document": content,
                "metadata": {
                    "batch_id": batch["id"], "batch_label": batch["label"],
                    "listing_id": row["listing_id"], "csv_record": position,
                    "csv_file": path.relative_to(Path(root)).as_posix(), "csv_sha256": checksum,
                    "title": row.get("title", ""), "source_url": row.get("source_url", ""),
                    "district": row.get("district", ""), "source_name": row.get("source_name", ""),
                },
            })
    return chunks


class CsvVectorStore:
    def __init__(self, root=DEFAULT_ROOT, path=DEFAULT_STORE, model_name=DEFAULT_MODEL,
                 revision=DEFAULT_REVISION, encoder=None):
        self.root, self.path = Path(root), Path(path)
        self.model_name, self.revision = model_name, revision
        self._encoder = encoder

    def _encode(self, texts):
        encoder = self._encoder or local_encoder(self.model_name, self.revision)
        return encoder.encode(texts)

    def _snapshot(self):
        chunks = load_chunks(self.root)
        signature = {"version": INDEX_VERSION, "model": self.model_name, "revision": self.revision,
                     "chunks": chunks}
        digest = hashlib.sha256(json.dumps(signature, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        return chunks, "rental_rows_" + digest[:40]

    def _client(self):
        import chromadb
        from chromadb.config import Settings

        return chromadb.PersistentClient(path=str(self.path), settings=Settings(anonymized_telemetry=False))

    def build(self):
        """Resume incomplete builds. Only mark ready after verifying the full ID set."""
        self.path.mkdir(parents=True, exist_ok=True)
        with FileLock(str(self.path / ".build.lock"), timeout=600):
            chunks, name = self._snapshot()
            collection = self._client().get_or_create_collection(
                name, embedding_function=None, configuration={"hnsw": {"space": "cosine", "ef_search": max(100, len(chunks))}},
                metadata={"state": "building", "model": self.model_name, "revision": self.revision},
            )
            expected = {chunk["id"] for chunk in chunks}
            existing = set(collection.get(include=[])["ids"])
            if existing - expected:
                raise IndexUnavailable("Chỉ mục hỏi đáp không khớp dữ liệu nguồn. Cần kiểm tra lại chỉ mục.")
            missing = [chunk for chunk in chunks if chunk["id"] not in existing]
            for offset in range(0, len(missing), 32):
                group = missing[offset:offset + 32]
                embeddings = self._encode([chunk["document"] for chunk in group])
                collection.upsert(ids=[c["id"] for c in group], documents=[c["document"] for c in group],
                                  metadatas=[c["metadata"] for c in group], embeddings=embeddings.tolist())
            if set(collection.get(include=[])["ids"]) != expected:
                raise IndexUnavailable("Chỉ mục hỏi đáp chưa đầy đủ.")
            collection.modify(metadata={"state": "ready", "model": self.model_name, "revision": self.revision})
            return {"collection": name, "count": len(chunks), "path": str(self.path), "model": self.model_name}

    def search(self, question):
        if not isinstance(question, str) or not question.strip() or len(question) > 2000:
            raise ValueError("Câu hỏi cần có từ 1 đến 2.000 ký tự.")
        chunks, name = self._snapshot()
        try:
            collection = self._client().get_collection(name, embedding_function=None)
        except Exception:
            raise IndexUnavailable("Chỉ mục hỏi đáp chưa sẵn sàng hoặc dữ liệu CSV đã thay đổi. Cần cập nhật chỉ mục.") from None
        if collection.metadata.get("state") != "ready" or collection.count() != len(chunks):
            raise IndexUnavailable("Chỉ mục hỏi đáp đang được cập nhật. Vui lòng thử lại sau.")
        vector = self._encode([question]).tolist()
        result = collection.query(query_embeddings=vector, n_results=min(8, len(chunks)),
                                  include=["documents", "metadatas", "distances"])
        sources = []
        for key, text, metadata, distance in zip(result["ids"][0], result["documents"][0],
                                                  result["metadatas"][0], result["distances"][0]):
            sources.append({"chunk_id": key, "document": text, **metadata,
                            "similarity": round(1 - float(distance), 6)})
        return {"sources": sources, "indexed_count": len(chunks), "collection": name}
