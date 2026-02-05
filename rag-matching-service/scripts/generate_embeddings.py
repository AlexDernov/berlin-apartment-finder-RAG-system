from src.my_embedding_service import EmbeddingService
from elasticsearch.helpers import bulk
from elasticsearch import Elasticsearch
import json
import sys
import os
sys.path.append(os.path.abspath("../src"))


def generate_and_store_embeddings(
    chunks_path: str,
    es: Elasticsearch,
    batch_size: int = 32
):
    """
    Generate embeddings for apartment chunks (from Step 1)
    and store them in Elasticsearch.
    """

    with open(chunks_path, "r", encoding="utf-8") as f:
        chunks = json.load(f)
    # Initialize embedding service
    embedder = EmbeddingService()

    # --- Feature Embeddings ---
    all_features = set(
        f for c in chunks for f in c.get("district_features", []))
    feature_to_embedding = {f: emb for f, emb in zip(
        all_features, embedder.embed_batch(list(all_features)))}

    # Process in batches
    actions = []

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        texts = [c["text"] for c in batch]
        # Generate embeddings
        embeddings = embedder.embed_batch(texts)
        # Prepare bulk actions
        for chunk, emb in zip(batch, embeddings):
            action = {
                "_index": "apartments",
                "_source": {
                    # IDs
                    "apartment_id": chunk["apartment_id"],
                    "chunk_id": chunk.get("chunk_id", chunk["apartment_id"]),
                    "chunk_type": chunk.get("chunk_type", "full_description"),

                    # RAG text + embedding
                    "text": chunk["text"],
                    "embedding": emb,

                    # Structured fields (Top-Level)
                    "price": float(chunk["price"]),
                    "rooms": float(chunk["rooms"]),
                    "size": float(chunk["size"]),
                    "address": chunk.get("address", "unknown"),
                    "floor": chunk.get("floor", "unknown"),
                    "apt_type": chunk.get("apt_type", "unknown"),
                    "first_tenant": chunk.get("first_tenant", "no"),
                    "neighborhood": chunk.get("neighborhood"),
                    "district": chunk.get("district"),
                    "district_id": int(chunk["district_id"]),
                    "district_features": chunk.get("district_features", []),

                    # Geo
                    "geo": {
                        "lat": float(chunk["geo"]["lat"]),
                        "lon": float(chunk["geo"]["lon"])
                    } if "geo" in chunk else None
                }
            }
            actions.append(action)

        if len(actions) >= 100:
            bulk(es, actions)
            actions = []

    if actions:
        bulk(es, actions)

    return feature_to_embedding


if __name__ == "__main__":
    es = Elasticsearch("http://localhost:9200")
    generate_and_store_embeddings("data/apartment_chunks.json", es)
    print("✅ Embeddings indexed")
