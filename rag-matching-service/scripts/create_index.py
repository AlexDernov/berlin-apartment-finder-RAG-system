import requests
import os
from dotenv import load_dotenv
from elasticsearch import Elasticsearch
from opensearchpy import OpenSearch
load_dotenv()

access_key = os.getenv("ACCESS_KEY")
access_secret = os.getenv("ACCESS_SECRET")
cluster_url = os.getenv("CLUSTER_URL")

# bonsai_url = f"https://{access_key}:{access_secret}@{cluster_url}"


def create_apartment_index(es: OpenSearch):
    """
    Create an Elasticsearch index for apartment chunks used in the RAG pipeline.

    The index schema is designed to support:
    - Semantic vector search using dense embeddings (KNN, cosine similarity)
    - Structured filtering (price, rooms, size, district, etc.)
    - Exact matching on categorical and district-level features
    - Geo-based queries using latitude/longitude points

    The mapping aligns with the output format produced by `generate_chunks()`.
    """

    index_body = {
        "settings": {
            "index": {
                "knn": True
            }
        },
        "mappings": {
            "properties": {
                # ------------------------------------------------------------------
                # Identifiers
                # ------------------------------------------------------------------
                # Stable apartment identifier
                "apartment_id": {"type": "keyword"},
                # Numeric district reference
                "district_id": {"type": "integer"},
                "chunk_id": {"type": "keyword"},      # Unique chunk identifier
                "chunk_type": {"type": "keyword"},    # e.g. "full", "summary"

                # ------------------------------------------------------------------
                # RAG text and vector embeddings
                # ------------------------------------------------------------------
                "text": {"type": "text"},
                "embedding": {
                    "type": "knn_vector",
                    "dimension": 384,            # Must match SentenceTransformer output
                    "method": {
                        "name": "hnsw",           # Algorithmus
                        "space_type": "cosinesimil",  # ← cosine similarity
                        "engine": "nmslib"        # ← Standard Engine in OpenSearch
                    }
                },

                # ------------------------------------------------------------------
                # Structured fields for filtering and ranking
                # ------------------------------------------------------------------
                "price": {"type": "float"},
                # Normalized in generate_chunks
                "rooms": {"type": "float"},
                "size": {"type": "float"},
                "address": {"type": "keyword"},
                "floor": {"type": "keyword"},
                "apt_type": {"type": "keyword"},     # Wohnung, Studio, etc.
                "first_tenant": {"type": "keyword"},  # yes / no
                "neighborhood": {"type": "keyword"},
                "district": {"type": "keyword"},
                # Exact feature matching
                "district_features": {"type": "keyword"},
                "district_feature_embeddings": {
                    "type": "knn_vector",
                    "dimension": 384,
                    "method": {
                        "name": "hnsw",
                        "space_type": "cosinesimil",
                        "engine": "nmslib"
                    }
                },

                # ------------------------------------------------------------------
                # Geospatial data
                # ------------------------------------------------------------------
                "geo": {
                    "type": "geo_point"  # Enables distance and bounding box queries
                }
            }
        }
    }
    # Index löschen falls vorhanden
    try:
        es.indices.delete(index="apartments_v2")
        print("🗑️  Alter Index gelöscht")
    except Exception:
        pass

    # Index erstellen
    response = es.indices.create(
        index="apartments_v2",
        body=index_body
    )
    print(f"📋 Index create response: {response}")


if __name__ == "__main__":
    print(f"Host: https://{cluster_url}")
    print(f"Key: {access_key}")

    es = OpenSearch(
        hosts=[{"host": cluster_url, "port": 443}],  # ← explizit Port 443
        http_auth=(access_key, access_secret),
        use_ssl=True,
        verify_certs=False,
        ssl_assert_hostname=False,
        ssl_show_warn=False,
        timeout=30,
    )

    print(f"Verbinde mit: https://{cluster_url}")
    print(f"Access Key: {access_key}")
    print(f"Access Secret Länge: {len(access_secret)}")

    # Verbindung testen
    try:
        info = es.info()
        print(f"✅ Verbindung zu Bonsai hergestellt!")
        print(f"Cluster: {info['cluster_name']}")
        print(f"Version: {info['version']['number']}")
    except Exception as e:
        print(f"❌ Verbindungsfehler: {e}")
        exit(1)

    # Index erstellen
    try:
        create_apartment_index(es)
        print("✅ Elasticsearch index 'apartments_v2' created")
    except Exception as e:
        print(f"❌ Fehler beim Erstellen des Index: {e}")
        exit(1)

    # Prüfen ob Index wirklich existiert  ← try/except statt direktes if
    try:
        exists = es.indices.exists(index="apartments_v2")
        if exists:
            print("✅ Index 'apartments_v2' existiert im Cluster")
        else:
            print("❌ Index 'apartments_v2' wurde nicht gefunden")
    except Exception as e:
        print(f"❌ Fehler beim Prüfen: {e}")
