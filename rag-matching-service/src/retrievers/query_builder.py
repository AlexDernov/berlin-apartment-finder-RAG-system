"""
Elasticsearch query builder for hybrid search.
Constructs Elasticsearch queries based on detected intent and parsed filters.
"""
from typing import Dict, Any, List

import numpy as np


class QueryBuilder:
    """
    Builds Elasticsearch queries for apartment retrieval.

    Supports three retrieval strategies:
        1. STRUCTURED: Only use boolean filters (price, rooms, apartment type, etc.)
        2. SEMANTIC: Only use KNN vector search with optional boost features
        3. HYBRID: Combine KNN search with structured filters and boost clauses

    Feature handling includes:
        - High boost (5.0): Strongly prefer apartments with these district features
        - Medium boost (2.0): Moderately prefer apartments with these features  
        - Negative blocking: Exclude any apartments containing these features
    """

    def __init__(self):
        # Handle data inconsistencies (e.g., 'ubahn' vs 'uban' in source data)
        self.FEATURE_ALIASES = {
            'ubahn hub': 'uban hub',  # Map correct spelling → actual value in index
        }

        # Boost multipliers for different feature importance levels
        self.HIGH_BOOST_MULTIPLIER = 5.0
        self.MEDIUM_BOOST_MULTIPLIER = 2.0

        # KNN parameters
        self.KNN_NUM_CANDIDATES = 300  # Number of candidates to consider before scoring

    def build_search_query(
        self,
        query_embedding: np.ndarray,
        filters: Dict[str, Any],
        k: int,
        intent: str
    ) -> Dict[str, Any]:
        """
        Construct an Elasticsearch query based on detected intent and parsed filters.

        Args:
            query_embedding: Vector representation of the user query
            filters: Dictionary of parsed filters from query parser
            k: Number of results to return
            intent: Retrieval strategy - "structured", "semantic", or "hybrid"

        Returns:
            Dict[str, Any]: Elasticsearch search body ready for execution

        Example:
            >>> query_emb = embedder.embed_text("quiet apartment with garden")
            >>> filters = {
            ...     "price__lte": 2000,
            ...     "rooms": 2,
            ...     "district_features_high_boost": ["low_crime_rate"],
            ...     "district_features_negative": ["active_nightlife"]
            ... }
            >>> search_body = builder.build_search_query(
            ...     query_emb, filters, k=10, intent="hybrid"
            ... )
        """
        # -----------------------------------------------------------------------
        # CLAUSE COLLECTORS
        # -----------------------------------------------------------------------
        # MUST conditions (filter context)
        structured_filters: List[Dict[str, Any]] = []
        # MUST NOT conditions (exclusions)
        must_not_clauses: List[Dict[str, Any]] = []
        # SHOULD conditions (boosting)
        should_clauses: List[Dict[str, Any]] = []

        # -----------------------------------------------------------------------
        # STRUCTURED FILTER CONSTRUCTION
        # -----------------------------------------------------------------------
        self._build_structured_filters(filters, structured_filters)

        # -----------------------------------------------------------------------
        # FEATURE BOOSTING (SHOULD CLAUSES)
        # -----------------------------------------------------------------------
        self._build_feature_boosts(filters, should_clauses)

        # -----------------------------------------------------------------------
        # NEGATIVE FEATURE BLOCKING (MUST NOT CLAUSES)
        # -----------------------------------------------------------------------
        self._build_negative_features(filters, must_not_clauses)

        # -----------------------------------------------------------------------
        # INTENT-SPECIFIC QUERY CONSTRUCTION
        # -----------------------------------------------------------------------
        return self._build_intent_query(
            intent, query_embedding, structured_filters,
            must_not_clauses, should_clauses, k
        )

    def _build_structured_filters(
        self,
        filters: Dict[str, Any],
        structured_filters: List[Dict[str, Any]]
    ) -> None:
        """Build structured filters (price, rooms, size, etc.)."""
        # Rooms filter with tolerance (±0.5 rooms for fuzzy matching)
        if "rooms" in filters:
            structured_filters.append({
                "range": {
                    "rooms": {
                        "gte": filters["rooms"] - 0.5,
                        "lte": filters["rooms"] + 0.5,
                    }
                }
            })

        # Price filters (less-than-or-equal, greater-than-or-equal)
        if "price__lte" in filters:
            structured_filters.append({
                "range": {
                    "price": {
                        "lte": filters["price__lte"]
                    }
                }
            })
        if "price__gte" in filters:
            structured_filters.append({
                "range": {
                    "price": {
                        "gte": filters["price__gte"]
                    }
                }
            })

        # Size filters
        if "size__gte" in filters:
            structured_filters.append({
                "range": {
                    "size": {
                        "gte": filters["size__gte"]
                    }
                }
            })
        if "size__lte" in filters:
            structured_filters.append({
                "range": {
                    "size": {
                        "lte": filters["size__lte"]
                    }
                }
            })

        # Exact match filters (term-level)
        if "floor" in filters:
            structured_filters.append({"term": {"floor": filters["floor"]}})

        if "apt_type" in filters:
            structured_filters.append(
                {"term": {"apt_type": filters["apt_type"]}})

        if "first_tenant" in filters:
            structured_filters.append(
                {"term": {"first_tenant": filters["first_tenant"]}})

        if "district_id" in filters:
            structured_filters.append(
                {"term": {"district_id": filters["district_id"]}})

        # Location query (constructed separately in query_parser)
        if "location_query" in filters:
            structured_filters.append(filters["location_query"])
            print(f"✓ Applied location query filter")

    def _build_feature_boosts(
        self,
        filters: Dict[str, Any],
        should_clauses: List[Dict[str, Any]]
    ) -> None:
        """Build feature boosting clauses (SHOULD clauses)."""
        # HIGH BOOST FEATURES
        if filters.get("district_features_high_boost"):
            for feature in filters["district_features_high_boost"]:
                # Apply aliases to handle data inconsistencies
                search_feature = self.FEATURE_ALIASES.get(feature, feature)
                should_clauses.append({
                    "term": {
                        "district_features.keyword": {
                            "value": search_feature,
                            "boost": self.HIGH_BOOST_MULTIPLIER
                        }
                    }
                })
                print(
                    f"   🔍 High boost: '{search_feature}' (from: '{feature}')")
            print(
                f"🔴 HIGH BOOST applied: {filters['district_features_high_boost']}")

        # MEDIUM BOOST FEATURES (secondary preferences)
        if filters.get("district_features_medium_boost"):
            for feature in filters["district_features_medium_boost"]:
                should_clauses.append({
                    "term": {
                        "district_features.keyword": {
                            "value": feature,
                            "boost": self.MEDIUM_BOOST_MULTIPLIER
                        }
                    }
                })
            print(
                f"🟡 MEDIUM BOOST applied: {filters['district_features_medium_boost']}")

    def _build_negative_features(
        self,
        filters: Dict[str, Any],
        must_not_clauses: List[Dict[str, Any]]
    ) -> None:
        """Build negative feature blocking clauses (MUST NOT clauses)."""
        if filters.get("district_features_negative"):
            for feature in filters["district_features_negative"]:
                if feature and feature.strip():  # Skip empty strings
                    # Apply aliases for consistency with positive features
                    search_feature = self.FEATURE_ALIASES.get(
                        feature.strip(), feature.strip())
                    must_not_clauses.append({
                        "term": {
                            "district_features.keyword": {
                                "value": search_feature
                            }
                        }
                    })
                    print(f"   ⛔ Excluding: '{search_feature}'")
            print(
                f"🔵 NEGATIVE Features: {filters['district_features_negative']}")

    def _build_intent_query(
        self,
        intent: str,
        query_embedding: np.ndarray,
        structured_filters: List[Dict[str, Any]],
        must_not_clauses: List[Dict[str, Any]],
        should_clauses: List[Dict[str, Any]],
        k: int
    ) -> Dict[str, Any]:
        """Build query based on intent (structured, semantic, or hybrid)."""

        # CASE 1: STRUCTURED ONLY - No vector search, just boolean logic
        if intent == "structured":
            return {
                "query": {
                    "bool": {
                        "filter": structured_filters,
                        "must_not": must_not_clauses,
                        "should": should_clauses,
                        "minimum_should_match": 0
                    }
                },
                "size": k,
                "_source": {"excludes": ["embedding"]}
            }

        # KNN BASE CONFIGURATION (for semantic and hybrid)
        knn_query = {
            "field": "embedding",
            "query_vector": query_embedding,
            "k": k * 3 if intent == "hybrid" else k,
            "num_candidates": self.KNN_NUM_CANDIDATES,
        }

        # Build filters for KNN query
        if structured_filters or must_not_clauses:
            bool_filter = {}

            if structured_filters:
                bool_filter["must"] = structured_filters
                print(f"✅ KNN MUST filters: {len(structured_filters)}")

            if must_not_clauses:
                bool_filter["must_not"] = must_not_clauses
                print(f"✅ KNN MUST NOT filters: {len(must_not_clauses)}")
                for clause in must_not_clauses:
                    feature = clause['term']['district_features.keyword']['value']
                    print(f"   ⛔ Active MUST NOT: '{feature}'")

            knn_query["filter"] = {"bool": bool_filter}
            print(f"🔍 KNN filter active with: {list(bool_filter.keys())}")

            if not structured_filters and must_not_clauses:
                print(
                    f"   📌 Pure MUST_NOT filter with {len(must_not_clauses)} clauses")
        else:
            print("🔍 KNN without filters")

        # CASE 2: SEMANTIC ONLY - Pure vector search with optional boosts
        if intent == "semantic":
            search_body = {
                "knn": knn_query,
                "size": k,
                "_source": {"excludes": ["embedding"]}
            }

            if should_clauses:
                search_body["query"] = {
                    "bool": {
                        "should": should_clauses,
                        "minimum_should_match": 0
                    }
                }
                print(f"✅ Added {len(should_clauses)} boost clauses")

            return search_body

        # CASE 3: HYBRID - Combine vector search with boolean boosting
        search_body = {
            "knn": knn_query,
            "size": k,
            "_source": {"excludes": ["embedding"]}
        }

        if should_clauses:
            search_body["query"] = {
                "bool": {
                    "should": should_clauses,
                    "minimum_should_match": 0
                }
            }
            print(f"✅ Hybrid: Added {len(should_clauses)} boost clauses")

        return search_body
