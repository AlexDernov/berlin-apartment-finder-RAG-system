from elasticsearch import Elasticsearch


def create_apartment_index(es: Elasticsearch):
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
                    "type": "dense_vector",
                    "dims": 384,            # Must match SentenceTransformer output
                    "index": True,          # Enables KNN vector search
                    "similarity": "cosine"  # Cosine similarity for semantic matching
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
                    "type": "dense_vector",
                    "dims": 384,
                    "index": True,
                    "similarity": "cosine"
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
    es.indices.delete(index="apartments_v2", ignore=[400, 404])
    # Create index if it does not already exist.
    # ignore=400 prevents errors when the index is already present.
    es.indices.create(
        index="apartments_v2",
        body=index_body,
        ignore=400
    )


if __name__ == "__main__":
    # Local Elasticsearch client (no authentication, dev setup)
    es = Elasticsearch("http://localhost:9200")

    # Create or validate index
    create_apartment_index(es)

    print("✅ Elasticsearch index 'apartments_v2' created")
