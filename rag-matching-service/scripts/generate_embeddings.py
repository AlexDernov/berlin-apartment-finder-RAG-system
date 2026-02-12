from src.embedding_service import EmbeddingService
from elasticsearch.helpers import bulk, BulkIndexError
from elasticsearch import Elasticsearch
import json
import os
import math

# ---------------------------------------------------------------------
# Path configuration
# ---------------------------------------------------------------------
# Resolve project base directory and data directory dynamically
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

# Ensure the data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Path where pre-computed district feature embeddings will be stored
FEATURE_EMBEDDINGS_PATH = os.path.join(DATA_DIR, "feature_embeddings.json")


def safe_float(value, default=0.0):
    """
    Safely convert a value to float.

    Handles:
    - None values
    - NaN values
    - Invalid types (strings, objects)

    Args:
        value: Input value to convert
        default: Fallback value if conversion fails

    Returns:
        float
    """
    if value is None:
        return default
    try:
        result = float(value)
        return default if math.isnan(result) else result
    except (ValueError, TypeError):
        return default


def generate_and_store_embeddings(
    chunks_path: str,
    es: Elasticsearch,
    batch_size: int = 32,
    save_processed_chunks: bool = True
):
    """
    Generate embeddings for apartment chunks and index them into Elasticsearch.

    This function performs the following steps:
    1. Load RAG-ready apartment chunks from JSON
    2. Generate embeddings for predefined district features
    3. Persist feature embeddings for later semantic matching
    4. Normalize and clean district feature formats
    5. Generate embeddings for apartment text chunks
    6. Index all data into Elasticsearch using bulk indexing

    Args:
        chunks_path: Path to apartment_chunks.json
        es: Initialized Elasticsearch client
        batch_size: Number of chunks processed per embedding batch
        save_processed_chunks: Whether to persist cleaned chunks to disk

    Returns:
        Dict mapping district feature → embedding vector
    """

    # -----------------------------------------------------------------
    # Load apartment chunks
    # -----------------------------------------------------------------
    with open(chunks_path, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    # Initialize sentence embedding service
    embedder = EmbeddingService()

    # -----------------------------------------------------------------
    # Define canonical district feature vocabulary
    # -----------------------------------------------------------------
    district_features = [
        'high sport coverage', 'various sport activities', 'gyms accessible',
        'pools accessible', 'low sport coverage', 'highly convenient',
        'daily convenience', 'commercial hotspot', 'shopping destination',
        'high bike infrastructure', 'low bike infrastructure',
        'medium bike infrastructure', 'very high bike infrastructure',
        'sbahn hub', 'public transport hub', 'bus tram hub', 'uban hub',
        'low crime rate', 'active nightlife', 'many evening venues',
        'many late venues', 'dining and drinks hub', 'good venue selection',
        'many cafes', 'culture hub', 'art district', 'music district',
        'core primary care hub', 'full spectrum healthcare',
        'high hospital density', 'many dental clinics', 'many pharmacies',
        'specialist hub', 'strong pediatric care',
        'strong primary adult care', 'sunday pharmacy access'
    ]

    # -----------------------------------------------------------------
    # Generate and persist embeddings for district-level features
    # -----------------------------------------------------------------
    feature_to_embedding = {
        feature: embedder.embed_text(feature)
        for feature in district_features
    }

    with open(FEATURE_EMBEDDINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(feature_to_embedding, f, ensure_ascii=False)

    print("✅ Feature embeddings saved")

    # -----------------------------------------------------------------
    # Helper: normalize district_features field
    # -----------------------------------------------------------------
    def parse_district_features(features_input):
        """
        Normalize district_features into a clean list of strings.

        Supports:
        - Lists
        - Multiline strings with bullet points
        - Empty / missing values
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

    # -----------------------------------------------------------------
    # Normalize chunks and optionally persist cleaned version
    # -----------------------------------------------------------------
    processed_chunks = []
    for chunk in chunks:
        processed = chunk.copy()
        processed["district_features"] = parse_district_features(
            chunk.get("district_features")
        )
        processed_chunks.append(processed)

    if save_processed_chunks:
        processed_chunks_path = os.path.join(
            DATA_DIR, "apartment_chunks_v2.json")
        with open(processed_chunks_path, "w", encoding="utf-8") as f:
            json.dump(processed_chunks, f, indent=2, ensure_ascii=False)
        print(f"✅ Verarbeitete Chunks gespeichert in: {processed_chunks_path}")

    # -----------------------------------------------------------------
    # Batch embedding + bulk indexing into Elasticsearch
    # -----------------------------------------------------------------
    actions = []

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]

        # Generate embeddings for apartment text
        texts = [c["text"] for c in batch]
        embeddings = embedder.embed_batch(texts)

        for chunk, emb in zip(batch, embeddings):
            action = {
                "_index": "apartments_v2",
                "_source": {
                    "apartment_id": chunk["apartment_id"],
                    "chunk_id": chunk.get("chunk_id", chunk["apartment_id"]),
                    "chunk_type": chunk.get("chunk_type", "full_description"),
                    "text": chunk["text"],
                    "embedding": emb,

                    # Structured filters
                    "price": safe_float(chunk.get("price")),
                    "rooms": safe_float(chunk.get("rooms")),
                    "size": safe_float(chunk.get("size")),
                    "address": chunk.get("address", "unknown"),
                    "floor": chunk.get("floor", "unknown"),
                    "apt_type": chunk.get("apt_type", "unknown"),
                    "first_tenant": chunk.get("first_tenant", "no"),
                    "neighborhood": chunk.get("neighborhood"),
                    "district": chunk.get("district"),
                    "district_id": int(chunk["district_id"])
                    if chunk.get("district_id") else 0,

                    # District-level semantics
                    "district_features": parse_district_features(
                        chunk.get("district_features")
                    ),

                    # Geo information (optional)
                    "geo": {
                        "lat": float(chunk["geo"]["lat"]),
                        "lon": float(chunk["geo"]["lon"])
                    } if "geo" in chunk else None
                }
            }
            actions.append(action)

        # Flush bulk actions periodically
        if len(actions) >= 100:
            try:
                success, failed = bulk(es, actions, stats_only=True)
                print(
                    f"✅ Batch indiziert: {success} erfolgreich, {failed} fehlgeschlagen")
                actions = []
            except BulkIndexError as e:
                print(f"❌ BulkIndexError: {len(e.errors)} Fehler im Batch")
                for error in e.errors[:2]:
                    print(f"  Fehler: {error}")
                raise

    # Final flush
    if actions:
        success, failed = bulk(es, actions, stats_only=True)
        print(
            f"✅ Finaler Batch: {success} erfolgreich, {failed} fehlgeschlagen")

    return feature_to_embedding


if __name__ == "__main__":
    # Initialize Elasticsearch client (local dev setup)
    es = Elasticsearch("http://localhost:9200")

    original_chunks_path = "data/apartment_chunks_v2.json"

    if not os.path.exists(original_chunks_path):
        print(
            f"❌ Original chunks Datei nicht gefunden: {original_chunks_path}")
        print("Verfügbare Dateien in data/:")
        for f in os.listdir("data"):
            print(f"  - {f}")
        exit(1)

    print(f"📥 Lese Original-Chunks von: {original_chunks_path}")
    print("🔄 Verarbeite district_features zu Listen...")

    generate_and_store_embeddings(
        chunks_path=original_chunks_path,
        es=es,
        batch_size=32,
        save_processed_chunks=True
    )

    print("✅ Apartment embeddings indexed")
    print("✅ Verarbeitete Chunks gespeichert als: data/apartment_chunks_v2.json")
