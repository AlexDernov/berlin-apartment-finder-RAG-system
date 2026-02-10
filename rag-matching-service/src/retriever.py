import re
import numpy as np
from typing import List, Dict, Any, Optional
from elasticsearch import Elasticsearch

from src.embedding_service import EmbeddingService

# =============================================================================
# District Feature Polarity Configuration
# =============================================================================
# Defines whether a district feature is considered positive or negative.
# This is used to:
# - Boost desired features (e.g. good infrastructure, culture, sports)
# - Explicitly exclude undesired features (e.g. low coverage, lack of amenities)
FEATURE_POLARITY: Dict[str, str] = {
    # Sports & recreation
    "high sport coverage": "positive",
    "various sport activities": "positive",
    "gyms accessible": "positive",
    "pools accessible": "positive",
    "low sport coverage": "negative",

    # Daily convenience & commerce
    "highly convenient": "positive",
    "daily convenience": "positive",
    "commercial hotspot": "positive",
    "shopping destination": "positive",

    # Cycling & mobility
    "high bike infrastructure": "positive",
    "very high bike infrastructure": "positive",
    "medium bike infrastructure": "positive",
    "low bike infrastructure": "negative",

    # Public transport
    "sbahn hub": "positive",
    "uban hub": "positive",
    "bus tram hub": "positive",
    "public transport hub": "positive",

    # Safety & nightlife
    "low crime rate": "positive",
    "active nightlife": "positive",
    "many evening venues": "positive",
    "many late venues": "positive",
    "dining and drinks hub": "positive",
    "good venue selection": "positive",
    "many cafes": "positive",

    # Culture
    "culture hub": "positive",
    "art district": "positive",
    "music district": "positive",

    # Healthcare
    "core primary care hub": "positive",
    "full spectrum healthcare": "positive",
    "high hospital density": "positive",
    "many dental clinics": "positive",
    "many pharmacies": "positive",
    "specialist hub": "positive",
    "strong pediatric care": "positive",
    "strong primary adult care": "positive",
    "sunday pharmacy access": "positive",
}


# =============================================================================
# ApartmentRetriever
# =============================================================================
# Hybrid semantic + structured retriever for apartment listings.
#
# Core responsibilities:
# - Embed user queries using a sentence transformer
# - Parse natural language into structured constraints
# - Match district features semantically with polarity awareness
# - Execute a filtered KNN search in Elasticsearch
# - Return de-duplicated, user-facing results
# =============================================================================
class ApartmentRetriever:
    def __init__(
        self,
        es_host: str = "http://localhost:9200",
        feature_to_embedding: Optional[Dict[str, List[float]]] = None,
    ):
        """
        Initialize the retriever.

        Args:
            es_host: Elasticsearch endpoint
            feature_to_embedding: Precomputed embeddings for district features
        """
        self.es = Elasticsearch(es_host)
        self.embedder = EmbeddingService()
        self.feature_to_embedding = feature_to_embedding or {}
        self.index_name = "apartments_v2"

    # -------------------------------------------------------------------------
    # Vector utilities
    # -------------------------------------------------------------------------
    @staticmethod
    def cosine_similarity(a: List[float], b: List[float]) -> float:
        """
        Compute cosine similarity between two vectors.
        """
        a = np.array(a)
        b = np.array(b)
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))

    # -------------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------------
    def retrieve(
        self,
        query: str,
        k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Main retrieval entry point.

        Pipeline:
        1. Embed the user query
        2. Parse structured filters from natural language
        3. Merge with externally provided filters
        4. Build and execute a KNN + boolean Elasticsearch query
        5. Format and de-duplicate results
        """
        # 1) Generate query embedding
        query_embedding = self.embedder.embed_text(query)

        # 2) Extract structured filters from the query
        parsed_filters = self._parse_query_for_filters(query)

        # 3) Merge external filters (explicit override)
        if filters:
            for key, value in filters.items():
                if value is not None:
                    parsed_filters[key] = value

        # 4) Build Elasticsearch KNN query
        search_body = self._build_knn_query(
            query_embedding=query_embedding,
            filters=parsed_filters,
            k=k,
        )

        # 5) Execute search (dict unpacking required for ES client)
        response = self.es.search(
            index=self.index_name,
            **search_body,
        )

        # 6) Post-process results
        return self._format_results(response, k)

    # -------------------------------------------------------------------------
    # Query parsing
    # -------------------------------------------------------------------------
    def _parse_query_for_filters(self, query: str) -> Dict[str, Any]:
        """
        Parse a natural language query into structured filters.

        Extracts:
        - Number of rooms
        - Price constraints
        - Size constraints
        - Apartment type
        - First-tenant flag
        - District feature preferences (semantic)
        """
        filters: Dict[str, Any] = {}
        ql = query.lower()

        # --- Rooms ------------------------------------------------------------
        room_patterns = [
            r"(\d+)\s*[-\s]*room",
            r"(\d+)\s*[-\s]*bedroom",
            r"(\d+)\s*[-\s]*zimmer",
            r"(\d+)\s*[-\s]*rm",
        ]
        for pattern in room_patterns:
            if m := re.search(pattern, ql):
                filters["rooms"] = float(m.group(1))
                break

        # --- Price ------------------------------------------------------------
        price_patterns = [
            r"under\s*\$?\s*(\d+)",
            r"up\s+to\s+\$?\s*(\d+)",
            r"max\s+\$?\s*(\d+)",
            r"less\s+than\s+\$?\s*(\d+)",
            r"bis\s+(\d+)",
        ]
        for pattern in price_patterns:
            if m := re.search(pattern, ql):
                filters["price__lte"] = float(m.group(1))
                break

        # --- Size -------------------------------------------------------------
        if m := re.search(r"at\s+least\s+(\d+)\s*sqm", ql):
            filters["size__gte"] = float(m.group(1))
        if m := re.search(r"up\s+to\s+(\d+)\s*sqm", ql):
            filters["size__lte"] = float(m.group(1))

        # --- Apartment type ---------------------------------------------------
        apartment_types = [
            "wohnung",
            "studio",
            "haus",
            "maisonette",
            "wg",
            "loft",
            "bungalow",
        ]
        for apt_type in apartment_types:
            if apt_type in ql:
                filters["apt_type"] = apt_type.capitalize()
                break

        # --- First tenant -----------------------------------------------------
        if "first tenant" in ql or "erstmieter" in ql:
            filters["first_tenant"] = "yes"

        # --- District features (semantic matching) ----------------------------
        self._match_district_features_semantic(ql, filters)

        return filters

    # -------------------------------------------------------------------------
    # District feature matching
    # -------------------------------------------------------------------------
    def _match_district_features_semantic(
        self,
        query: str,
        filters: Dict[str, Any],
        threshold: float = 0.55,
        max_features: int = 3,
    ) -> None:
        """
        Match district-level features using semantic similarity.

        Supports:
        - Positive intent (e.g. "with bike and culture")
        - Negative intent (e.g. "without nightlife")
        - Automatic blocking of opposing feature polarities
        """
        if not self.feature_to_embedding:
            return

        query_emb = self.embedder.embed_text(query)
        query_lower = query.lower()

        # Infer intent from linguistic cues
        user_wants_positive = any(
            w in query_lower for w in ["with", "has", "good", "great", "excellent", "and", "und"]
        )
        user_wants_negative = any(
            w in query_lower for w in ["without", "no", "not", "avoid", "bad", "poor", "lack", "ohne"]
        )

        scored_positive: List[tuple] = []
        scored_negative: List[tuple] = []

        # Score all known district features
        for feature, feat_emb in self.feature_to_embedding.items():
            sim = self.cosine_similarity(query_emb, feat_emb)
            polarity = FEATURE_POLARITY.get(feature)

            if sim >= threshold:
                if polarity == "positive":
                    scored_positive.append((feature, sim))
                elif polarity == "negative":
                    scored_negative.append((feature, sim))

        # --- Positive intent --------------------------------------------------
        if user_wants_positive or (scored_positive and not user_wants_negative):
            scored_positive.sort(key=lambda x: x[1], reverse=True)
            filters["district_features_positive"] = [
                f for f, _ in scored_positive[:max_features]
            ]

            # Automatically block conflicting negative features
            negative_to_block: List[str] = []
            for positive_feature in filters.get("district_features_positive", []):
                fl = positive_feature.lower()

                if "bike" in fl:
                    negative_to_block.extend(
                        f for f, p in FEATURE_POLARITY.items()
                        if "bike" in f.lower() and p == "negative"
                    )
                elif any(w in fl for w in ["sport", "gym", "pool"]):
                    negative_to_block.extend(
                        f for f, p in FEATURE_POLARITY.items()
                        if any(w in f.lower() for w in ["sport", "gym", "pool"])
                        and p == "negative"
                    )

            if negative_to_block:
                filters["district_features_negative"] = list(set(negative_to_block))

        # --- Negative intent --------------------------------------------------
        elif user_wants_negative:
            scored_negative.sort(key=lambda x: x[1], reverse=True)
            filters["district_features_negative"] = [
                f for f, _ in scored_negative[:max_features]
            ]

    # -------------------------------------------------------------------------
    # Elasticsearch query construction
    # -------------------------------------------------------------------------
    def _build_knn_query(
        self,
        query_embedding: List[float],
        filters: Dict[str, Any],
        k: int,
    ) -> Dict[str, Any]:
        """
        Build an Elasticsearch 8.x compatible KNN query with boolean filters.
        """
        must_clauses: List[Dict[str, Any]] = []
        must_not_clauses: List[Dict[str, Any]] = []

        # --- Rooms (tolerant range) ------------------------------------------
        if "rooms" in filters:
            rooms_val = float(filters["rooms"])
            must_clauses.append(
                {
                    "range": {
                        "rooms": {
                            "gte": rooms_val - 0.5,
                            "lte": rooms_val + 0.5,
                        }
                    }
                }
            )

        # --- Positive district features (at least one must match) -------------
        if filters.get("district_features_positive"):
            should_clauses = [
                {"term": {"district_features.keyword": f.strip()}}
                for f in filters["district_features_positive"]
                if f.strip()
            ]
            if should_clauses:
                must_clauses.append(
                    {
                        "bool": {
                            "should": should_clauses,
                            "minimum_should_match": 1,
                        }
                    }
                )

        # --- Negative district features (hard exclusion) ----------------------
        if filters.get("district_features_negative"):
            for feature in filters["district_features_negative"]:
                if feature.strip():
                    must_not_clauses.append(
                        {"term": {"district_features.keyword": feature.strip()}}
                    )

        # --- Generic filters (price, size, type, etc.) ------------------------
        for key, value in filters.items():
            if key in {
                "rooms",
                "district_features_positive",
                "district_features_negative",
            }:
                continue

            if key.endswith("__lte"):
                field = key.replace("__lte", "")
                must_clauses.append({"range": {field: {"lte": float(value)}}})
            elif key.endswith("__gte"):
                field = key.replace("__gte", "")
                must_clauses.append({"range": {field: {"gte": float(value)}}})
            elif value not in (None, "unknown"):
                must_clauses.append({"term": {key: value}})

        # --- KNN clause -------------------------------------------------------
        knn_clause: Dict[str, Any] = {
            "field": "embedding",
            "query_vector": query_embedding,
            "k": k*2,
            "num_candidates": 100,
        }

        if must_clauses or must_not_clauses:
            bool_filter: Dict[str, Any] = {}
            if must_clauses:
                bool_filter["must"] = must_clauses
            if must_not_clauses:
                bool_filter["must_not"] = must_not_clauses
            knn_clause["filter"] = {"bool": bool_filter}

        return {
            "knn": knn_clause,
            "size": k,
            "_source": {"excludes": ["embedding"]},
        }

    # -------------------------------------------------------------------------
    # Result formatting
    # -------------------------------------------------------------------------
    def _format_results(self, res: Dict[str, Any], k: int) -> List[Dict[str, Any]]:
        """
        Convert Elasticsearch hits into a clean, de-duplicated result list.
        """
        hits = res["hits"]["hits"]
        results: List[Dict[str, Any]] = []
        seen_apartment_ids = set()

        for hit in hits:
            src = hit["_source"]
            apartment_id = src["apartment_id"]

            # Prevent duplicate apartments from multiple chunks
            if apartment_id in seen_apartment_ids:
                continue

            seen_apartment_ids.add(apartment_id)

            results.append(
                {
                    "apartment_id": apartment_id,
                    "chunk_id": src.get("chunk_id"),
                    "text": src.get("text"),
                    "score": hit["_score"],
                    "price": src.get("price"),
                    "rooms": src.get("rooms"),
                    "size": src.get("size"),
                    "apt_type": src.get("apt_type"),
                    "district": src.get("district"),
                    "neighborhood": src.get("neighborhood"),
                    "district_features": src.get("district_features", []),
                    "geo": src.get("geo"),
                }
            )

        return results[:k]
