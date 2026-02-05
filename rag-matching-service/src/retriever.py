from typing import List, Dict, Any, Optional
from elasticsearch import Elasticsearch
from my_embedding_service import EmbeddingService
import numpy as np
import re


class ApartmentRetriever:
    """
    Core retrieval component for apartment search with full filtering support.
    """

    def __init__(self, es_host: str = "http://localhost:9200", feature_to_embedding=None):
        self.es = Elasticsearch(es_host)
        self.embedder = EmbeddingService()
        self.feature_to_embedding = feature_to_embedding

    def cosine_similarity(self, a, b):
        """Compute cosine similarity between two vectors."""
        a = np.array(a)
        b = np.array(b)
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

    def retrieve(
        self,
        query: str,
        k: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top-k relevant apartment chunks with optional filters.
        """
        # 1. Generate query embedding
        query_embedding = self.embedder.embed_text(query)

        # 2. Parse filters from query text
        parsed_filters = self._parse_query(query)

        # 3. Merge with explicit filters
        if filters:
            parsed_filters.update(filters)

        # 4. Build Elasticsearch query
        search_body = self._build_query(
            query_embedding=query_embedding,
            filters=parsed_filters,
            k=k
        )

        # 5. Execute search
        response = self.es.search(
            index="apartments",
            body=search_body
        )

        # 6. Format results
        return self._format_results(response, k)

    def _parse_query(self, query: str) -> Dict[str, Any]:
        """
        Extract structured filters from query text for all relevant apartment fields.
        """
        filters = {}
        query_lower = query.lower()

        # --- Numeric / range filters ---
        price = re.search(r"under\s*\$?(\d+)", query_lower)
        if price:
            filters["price__lte"] = float(price.group(1))

        size_min = re.search(r"at\s+least\s+(\d+)\s*sqm", query_lower)
        if size_min:
            filters["size__gte"] = float(size_min.group(1))

        size_max = re.search(r"up to\s+(\d+)\s*sqm", query_lower)
        if size_max:
            filters["size__lte"] = float(size_max.group(1))

        rooms = re.search(r"(\d+)\s*room", query_lower)
        if rooms:
            filters["rooms"] = float(rooms.group(1))

        # --- Categorical / exact-match filters ---
        # --- Apartment type filter ---
        apartment_types = ["Wohnung", "Studio", "Haus",
                           "Maisonette", "WG", "Loft", "Bungalow"]
        for t in apartment_types:
            if t.lower() in query_lower:
                filters["apt_type"] = t
                break

        if "first tenant" in query_lower:
            filters["first_tenant"] = "yes"

        # --- Location / neighborhood / district ---
        neighborhood_match = re.search(r"in\s+([a-zA-Z\s]+)", query)
        if neighborhood_match:
            filters["neighborhood"] = neighborhood_match.group(1).strip()

        district_match = re.search(r"district\s+([a-zA-Z\s]+)", query)
        if district_match:
            filters["district"] = district_match.group(1).strip()

        # --- Floor filter ---
        floor_match = re.search(r"floor\s+(\d+)", query_lower)
        if floor_match:
            filters["floor"] = floor_match.group(1)

        # --- Address filter (simple substring match) ---
        address_match = re.search(r"at\s+([\w\s\d,.]+)", query)
        if address_match:
            filters["address"] = address_match.group(1).strip()

        # --- Embedding-based district_features ---
        if self.feature_to_embedding:
            keywords = ["bike", "gym", "pool", "convenient", "shopping",
                        "nightlife", "dining", "culture", "healthcare"]
            matched_features = set()
            query_embeddings = self.embedder.embed_batch(keywords)
            for q_emb in query_embeddings:
                for feature, f_emb in self.feature_to_embedding.items():
                    # Threshold anpassen
                    if self.cosine_similarity(q_emb, f_emb) >= 0.7:
                        matched_features.add(feature)
            if matched_features:
                filters["district_features"] = list(matched_features)

        return filters

    def _build_query(self, query_embedding, filters, k):
        """
        Build hybrid query with embedding + full structured filters.
        """
        body = {
            "size": k,
            "query": {
                "bool": {
                    "must": {
                        "knn": {
                            "field": "embedding",
                            "query_vector": query_embedding,
                            "k": k * 2,
                            "num_candidates": 100
                        }
                    },
                    "filter": []
                }
            },
            "_source": {"excludes": ["embedding"]}
        }

        # Map filters to Elasticsearch
        for key, value in filters.items():
            # Numeric ranges: __lte / __gte
            if key.endswith("__lte"):
                field = key.replace("__lte", "")
                body["query"]["bool"]["filter"].append(
                    {"range": {field: {"lte": value}}})
            elif key.endswith("__gte"):
                field = key.replace("__gte", "")
                body["query"]["bool"]["filter"].append(
                    {"range": {field: {"gte": value}}})
            # Terms queries
            elif key == "district_features" and isinstance(value, list):
                body["query"]["bool"]["filter"].append({"terms": {key: value}})
            else:
                body["query"]["bool"]["filter"].append({"term": {key: value}})

        return body

    def _format_results(self, response, k):
        """Format ES response into structured results with all fields."""
        hits = response["hits"]["hits"]
        results = []

        for hit in hits:
            src = hit["_source"]
            results.append({
                "apartment_id": src["apartment_id"],
                "chunk_id": src["chunk_id"],
                "chunk_type": src.get("chunk_type", "full_description"),
                "text": src["text"],
                "score": hit["_score"],
                "price": src.get("price"),
                "rooms": src.get("rooms"),
                "size": src.get("size"),
                "address": src.get("address", "unknown"),
                "floor": src.get("floor", "unknown"),
                "apt_type": src.get("apt_type", "unknown"),
                "first_tenant": src.get("first_tenant", "no"),
                "neighborhood": src.get("neighborhood", "unknown"),
                "district": src.get("district", "unknown"),
                "district_id": src.get("district_id"),
                "district_features": src.get("district_features", []),
                "geo": src.get("geo")
            })

        # Sort by score descending
        return sorted(results, key=lambda x: x["score"], reverse=True)[:k]
