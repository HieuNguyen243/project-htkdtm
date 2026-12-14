"""Build local Chroma embeddings from the canonical CSV files in the batch catalog."""
import argparse
import json
from pathlib import Path
import sys

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src/backend"))
sys.path.insert(0, str(PROJECT / "src/frontend"))

from config import service_setting
from ai.csv_vector_store import CsvVectorStore, LocalEncoder, DEFAULT_MODEL, DEFAULT_REVISION, DEFAULT_STORE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-model", action="store_true", help="Allow downloading embedding model weights")
    args = parser.parse_args()
    model = service_setting("CHATBOT_EMBEDDING_MODEL", DEFAULT_MODEL) or DEFAULT_MODEL
    revision = service_setting("CHATBOT_EMBEDDING_REVISION", DEFAULT_REVISION) or DEFAULT_REVISION
    encoder = LocalEncoder(model, revision, download=args.download_model)
    store = CsvVectorStore(path=service_setting("CHATBOT_CHROMA_PATH", str(DEFAULT_STORE)) or str(DEFAULT_STORE),
                           model_name=model, revision=revision, encoder=encoder)
    print(json.dumps(store.build(), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
