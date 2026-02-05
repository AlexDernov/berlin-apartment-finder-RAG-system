from elasticsearch import Elasticsearch


def create_apartment_index(es: Elasticsearch):
    """
     Create Elasticsearch index for apartment chunks
    with vector and structured fields matching generate_chunks output.
    """

    index_body = {
        "mappings": {
            "properties": {
                # IDs
                "apartment_id": {"type": "keyword"},
                "district_id": {"type": "integer"},
                "chunk_id": {"type": "keyword"},
                "chunk_type": {"type": "keyword"},

                # RAG text + embeddings
                "text": {"type": "text", "analyzer": "english"},
                "embedding": {
                    "type": "dense_vector",
                    "dims": 384,
                    "index": True,
                    "similarity": "cosine"
                },

                # Strukturierte Felder
                "price": {"type": "float"},
                "rooms": {"type": "float"},  # cast in generate_chunks
                "size": {"type": "float"},
                "address": {"type": "keyword"},
                "floor": {"type": "keyword"},
                "apt_type": {"type": "keyword"},
                "first_tenant": {"type": "keyword"},
                "neighborhood": {"type": "keyword"},
                "district": {"type": "keyword"},
                "district_features": {"type": "text", "analyzer": "english"},

                # Geo
                "geo": {"type": "geo_point"}
            }
        }
    }

    es.indices.create(
        index="apartments",
        body=index_body,
        ignore=400  # index already exists
    )


if __name__ == "__main__":
    es = Elasticsearch("http://localhost:9200")
    create_apartment_index(es)
    print("✅ Elasticsearch index created")
