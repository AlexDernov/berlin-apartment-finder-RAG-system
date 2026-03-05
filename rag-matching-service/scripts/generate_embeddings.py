from src.embedding_service import EmbeddingService
from elasticsearch.helpers import bulk, BulkIndexError
from elasticsearch import Elasticsearch
from opensearchpy import OpenSearch                    # ← geändert
from opensearchpy.helpers import bulk, BulkIndexError
import json
import os
import math
import numpy as np
from pathlib import Path
from typing import Any, Dict, List
"""
Embedding & Indexing Pipeline
=============================

This module performs the following tasks:

1. Load preprocessed apartment chunks
2. Generate semantic embeddings for:
   - Apartment descriptions
   - District-level features
3. Normalize structured fields
4. Persist feature embeddings
5. Bulk index enriched documents into Elasticsearch

Designed for:
- Offline preprocessing
- Elasticsearch 8.x
- Hybrid semantic + structured retrieval systems
"""

# =============================================================================
# PATH CONFIGURATION
# =============================================================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CONFIG_DIR = BASE_DIR / "config"

DATA_DIR.mkdir(exist_ok=True)

FEATURE_EMBEDDINGS_PATH = DATA_DIR / "feature_embeddings.json"


# =============================================================================
# CONFIG LOADING
# =============================================================================

def load_district_features_from_polarity(
    config_path: Path = CONFIG_DIR
) -> List[str]:
    """
    Load canonical district features from feature_polarity.json.

    Returns
    -------
    List[str]
        List of district-level feature names.
    """
    polarity_path = config_path / "feature_polarity.json"

    with open(polarity_path, encoding="utf-8") as f:
        polarity_data = json.load(f)

    return list(polarity_data.keys())


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Safely convert a value to float.

    Handles:
    - None
    - NaN
    - Invalid string/object types
    """
    if value is None:
        return default

    try:
        result = float(value)
        return default if math.isnan(result) else result
    except (ValueError, TypeError):
        return default


def normalize_district_features(features_input: Any) -> List[str]:
    """
    Normalize district_features field into a clean list of strings.

    Supported input formats:
    - List[str]
    - Multiline bullet string
    - None / empty values
    """
    if not features_input:
        return []

    if isinstance(features_input, list):
        return [str(f).strip() for f in features_input if f]

    if isinstance(features_input, str):
        lines = features_input.strip().split("\n")
        features = []

        for line in lines:
            line = line.strip()
            if line.startswith("-"):
                line = line[1:].strip()
            if line:
                features.append(line)

        return features

    return []


# =============================================================================
# MAIN PIPELINE
# =============================================================================

def generate_and_store_embeddings(
    chunks_path: str,
    es: OpenSearch,
    batch_size: int = 32,
    save_processed_chunks: bool = True
) -> Dict[str, List[float]]:
    """
    Generate embeddings and index apartment data into Elasticsearch.

    Pipeline
    --------
    1. Load apartment chunks
    2. Generate district feature embeddings
    3. Persist feature embeddings
    4. Normalize chunks
    5. Generate text embeddings in batches
    6. Bulk index into Elasticsearch

    Parameters
    ----------
    chunks_path : str
        Path to apartment_chunks JSON file.
    es : Elasticsearch
        Initialized Elasticsearch client.
    batch_size : int
        Number of text chunks embedded per batch.
    save_processed_chunks : bool
        Whether to persist cleaned chunks to disk.

    Returns
    -------
    Dict[str, List[float]]
        Mapping of district feature → embedding vector.
    """

    # -------------------------------------------------------------------------
    # Load chunks
    # -------------------------------------------------------------------------
    with open(chunks_path, encoding="utf-8") as f:
        chunks = json.load(f)

    embedder = EmbeddingService()

    # -------------------------------------------------------------------------
    # Generate district feature embeddings
    # -------------------------------------------------------------------------
    district_features = load_district_features_from_polarity()

    feature_to_embedding = {
        feature: embedder.embed_text(feature)
        for feature in district_features
    }

    with open(FEATURE_EMBEDDINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(feature_to_embedding, f, ensure_ascii=False)

    print("Feature embeddings saved.")

    # -------------------------------------------------------------------------
    # Normalize chunks
    # -------------------------------------------------------------------------
    processed_chunks = []

    for chunk in chunks:
        processed = chunk.copy()
        processed["district_features"] = normalize_district_features(
            chunk.get("district_features")
        )
        processed_chunks.append(processed)

    if save_processed_chunks:
        processed_chunks_path = DATA_DIR / "apartment_chunks_v2.json"

        with open(processed_chunks_path, "w", encoding="utf-8") as f:
            json.dump(processed_chunks, f, indent=2, ensure_ascii=False)

        print(f"Processed chunks stored at: {processed_chunks_path}")

    # -------------------------------------------------------------------------
    # Batch embedding + bulk indexing
    # -------------------------------------------------------------------------
    actions = []

    for i in range(0, len(processed_chunks), batch_size):

        batch = processed_chunks[i:i + batch_size]
        texts = [c["text"] for c in batch]
        embeddings = embedder.embed_batch(texts)

        for chunk, emb in zip(batch, embeddings):

            feature_embs = [
                feature_to_embedding[f]
                for f in chunk.get("district_features", [])
                if f in feature_to_embedding
            ]

            district_feature_emb = (
                np.mean(feature_embs, axis=0).tolist()
                if feature_embs else None
            )

            action = {
                "_index": "apartments_v2",
                "_source": {
                    "apartment_id": chunk["apartment_id"],
                    "chunk_id": chunk.get("chunk_id", chunk["apartment_id"]),
                    "chunk_type": chunk.get("chunk_type", "full_description"),
                    "text": chunk["text"],
                    "embedding": emb,

                    # Structured attributes
                    "price": safe_float(chunk.get("price")),
                    "rooms": safe_float(chunk.get("rooms")),
                    "size": safe_float(chunk.get("size")),
                    "address": chunk.get("address", "unknown"),
                    "floor": chunk.get("floor", "unknown"),
                    "apt_type": chunk.get("apt_type", "unknown"),
                    "first_tenant": chunk.get("first_tenant", "no"),
                    "neighborhood": chunk.get("neighborhood"),
                    "district": chunk.get("district"),
                    "district_id": (
                        int(chunk["district_id"])
                        if chunk.get("district_id") else 0
                    ),

                    # District semantics
                    "district_features": chunk.get("district_features", []),
                    "district_feature_embeddings": district_feature_emb,

                    # Optional geo
                    "geo": (
                        {
                            "lat": float(chunk["geo"]["lat"]),
                            "lon": float(chunk["geo"]["lon"]),
                        }
                        if "geo" in chunk else None
                    ),
                },
            }

            actions.append(action)

        # Flush periodically
        if len(actions) >= 100:
            try:
                success, failed = bulk(es, actions, stats_only=True)
                print(f"Batch indexed: {success} success | {failed} failed")
                actions = []
            except BulkIndexError as e:
                print(f"Bulk indexing error: {len(e.errors)} failures")
                raise

    # Final flush
    if actions:
        success, failed = bulk(es, actions, stats_only=True)
        print(f"Final batch indexed: {success} success | {failed} failed")

    return feature_to_embedding


# =============================================================================
# SCRIPT ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    access_key = os.getenv("ACCESS_KEY")
    access_secret = os.getenv("ACCESS_SECRET")
    cluster_url = os.getenv("CLUSTER_URL")

    es = OpenSearch(
        hosts=[{"host": cluster_url, "port": 443}],  # ← explizit Port 443
        http_auth=(access_key, access_secret),
        use_ssl=True,
        verify_certs=False,
        ssl_assert_hostname=False,
        ssl_show_warn=False,
        timeout=30,
    )
    original_chunks_path = DATA_DIR / "apartment_chunks_v2.json"

    if not original_chunks_path.exists():
        print(f"Chunks file not found: {original_chunks_path}")
        print("Available files in data/:")
        for f in DATA_DIR.iterdir():
            print(f" - {f.name}")
        exit(1)

    print(f"Reading chunks from: {original_chunks_path}")
    print("Processing and indexing...")

    generate_and_store_embeddings(
        chunks_path=str(original_chunks_path),
        es=es,
        batch_size=32,
        save_processed_chunks=True,
    )

    print("Apartment embeddings successfully indexed.")
