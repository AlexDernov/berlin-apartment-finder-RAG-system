"""
Elasticsearch query builder for hybrid search.
Constructs Elasticsearch queries based on detected intent and parsed filters.
"""
from typing import Dict, Any, List
import json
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

    def __init__(self, es):
        # Handle data inconsistencies (e.g., 'ubahn' vs 'uban' in source data)
        self.FEATURE_ALIASES = {
            'ubahn hub': 'uban hub',  # Map correct spelling → actual value in index
        }
        self.es = es
        # Boost multipliers for different feature importance levels
        self.HIGH_BOOST_MULTIPLIER = 5.0
        self.MEDIUM_BOOST_MULTIPLIER = 2.0

        # KNN parameters
        self.KNN_NUM_CANDIDATES = 300  # Number of candidates to consider before scoring

    def build_search_query(
        self,
        query_embedding: np.ndarray,
        filters: Dict[str, Any],
        feature_weights: Dict[str, float],
        negative_features: List[str],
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
        # must_not_clauses: List[Dict[str, Any]] = []
        # SHOULD conditions (boosting)
        should_clauses: List[Dict[str, Any]] = []

        # -----------------------------------------------------------------------
        # STRUCTURED FILTER CONSTRUCTION
        # -----------------------------------------------------------------------
        self._build_structured_filters(filters, structured_filters)

        # -----------------------------------------------------------------------
        # FEATURE BOOSTING (SHOULD CLAUSES)
        # -----------------------------------------------------------------------
        self._build_feature_boosts(filters, feature_weights, should_clauses)

        # -----------------------------------------------------------------------
        # NEGATIVE FEATURE BLOCKING (MUST NOT CLAUSES)
        # -----------------------------------------------------------------------
        must_not_clauses = self._build_negative_feature_clauses(
            negative_features)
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
        # Tolerance: ± min(50, 10%) to allow for price flexibility
        if "price__lte" in filters:
            structured_filters.append({
                "range": {
                    "price": {
                        "lte": filters["price__lte"] + max(50, 0.1 * filters["price__lte"])
                    }
                }
            })
        if "price__gte" in filters:
            structured_filters.append({
                "range": {
                    "price": {
                        "gte": filters["price__gte"] - max(50, 0.1 * filters["price__gte"])
                    }
                }
            })

        # Size filters with tolerance (±5 sqm)
        if "size__gte" in filters:
            structured_filters.append({
                "range": {
                    "size": {
                        "gte": filters["size__gte"] - 5.0
                    }
                }
            })
        if "size__lte" in filters:
            structured_filters.append({
                "range": {
                    "size": {
                        "lte": filters["size__lte"] + 5.0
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
        feature_weights: Dict[str, float],
        should_clauses: List[Dict[str, Any]]
    ) -> None:
        """
        Build feature boosting clauses with contextual weights.

        Args:
            filters: Dictionary with district_features_high_boost and district_features_medium_boost
            feature_weights: Dictionary with contextual weights for each feature
            should_clauses: List to append boost clauses to
        """
        print(f"\n⚡ APPLYING CONTEXTUAL WEIGHTS:")

        # Collect all features from filters
        all_features = []

        if filters.get("district_features_high_boost"):
            all_features.extend(filters["district_features_high_boost"])

        if filters.get("district_features_medium_boost"):
            all_features.extend(filters["district_features_medium_boost"])

        # Apply contextual weights to each feature
        for feature in all_features:
            # Get contextual weight (if exists, otherwise use default 1.0)
            contextual_weight = feature_weights.get(feature, 1.0)

            # Skip if weight is too small or use minimum threshold
            if contextual_weight < 0.1:
                print(
                    f"   ⚠️ Skipping {feature} (weight too small: {contextual_weight:.3f})")
                continue

            # Apply aliases
            search_feature = self.FEATURE_ALIASES.get(feature, feature)

            # Calculate final boost
            # Base + contextual multiplier
            base_boost = self.HIGH_BOOST_MULTIPLIER  # 5.0
            final_boost = base_boost * contextual_weight

            # Limit boost to avoid extreme values
            final_boost = min(max(final_boost, 0.1), 10.0)

            should_clauses.append({
                "term": {
                    "district_features.keyword": {
                        "value": search_feature,
                        "boost": final_boost
                    }
                }
            })
            print(
                f"   📍 {feature}: base boost {base_boost} × weight {contextual_weight:.3f} = {final_boost:.3f}")

        # For backward compatibility, display feature groups
        if filters.get("district_features_high_boost"):
            print(
                f"🔴 HIGH BOOST features (with weights): {filters['district_features_high_boost']}")
        if filters.get("district_features_medium_boost"):
            print(
                f"🟡 MEDIUM BOOST features (with weights): {filters['district_features_medium_boost']}")

    def _build_negative_feature_clauses(self, negative_features: List[str]) -> List[Dict[str, Any]]:
        """
        Build MUST NOT clauses ONLY for features user wants to exclude.

        Args:
            negative_features: List of features that user explicitly wants to exclude
                            (e.g., ['active nightlife', 'many late venues'])

        Returns:
            List[Dict[str, Any]]: List of MUST NOT clauses for Elasticsearch
        """
        must_not_clauses = []

        if negative_features:
            print(f"\n🔧 EXCLUDING SPECIFIED FEATURES ONLY:")
            for feature in negative_features:
                if feature and feature.strip():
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
            print(f"🔵 Total features excluded: {len(negative_features)}")

        return must_not_clauses

    def _get_valid_apartment_ids(self, must_not_clauses: List[Dict[str, Any]]) -> List[str]:
        """
        Get list of apartment_ids that do NOT contain negative features.
        """
        if not must_not_clauses:
            return None

        print(f"\n🔍 RETRIEVING APARTMENT IDs WITHOUT NEGATIVE FEATURES:")
        for clause in must_not_clauses:
            feature = clause['term']['district_features.keyword']['value']
            print(f"   Excluding feature: '{feature}'")

        # Build bool query for MUST NOT
        query = {
            "query": {
                "bool": {
                    "must_not": must_not_clauses
                }
            },
            "_source": ["apartment_id", "district_features"],
            "size": 10000  # Get maximum
        }

        try:
            # Execute search
            result = self.es.search(index="apartments_v2", body=query)
            valid_ids = []

            # Check EACH apartment for forbidden features
            for hit in result['hits']['hits']:
                apt_id = hit['_source']['apartment_id']
                features = hit['_source'].get('district_features', [])

                # Check if any forbidden features present
                has_forbidden = False
                for clause in must_not_clauses:
                    forbidden_feature = clause['term']['district_features.keyword']['value']
                    if forbidden_feature in features:
                        has_forbidden = True
                        break

                if not has_forbidden:
                    valid_ids.append(apt_id)

            return valid_ids

        except Exception as e:
            print(f"❌ Error retrieving valid IDs: {e}")
            return []

    def _build_intent_query(
        self,
        intent: str,
        query_embedding: np.ndarray,
        structured_filters: List[Dict[str, Any]],
        must_not_clauses: List[Dict[str, Any]],
        should_clauses: List[Dict[str, Any]],
        k: int
    ) -> Dict[str, Any]:
        """
        Build the final query based on the specified intent/strategy.

        Implements three retrieval strategies:
        - structured: Pure boolean filtering with boosts
        - semantic: Pure KNN vector search with boosts
        - hybrid: Combined KNN search with filters and boosts

        For negative feature exclusion in semantic/hybrid modes, uses a two-stage approach:
        1. Pre-filter to get IDs of apartments without excluded features
        2. Apply ID filter to KNN query

        Args:
            intent: Retrieval strategy - "structured", "semantic", or "hybrid"
            query_embedding: Vector representation of the user query
            structured_filters: List of MUST filter clauses
            must_not_clauses: List of MUST NOT exclusion clauses
            should_clauses: List of SHOULD boost clauses
            k: Number of results to return

        Returns:
            Dict[str, Any]: Complete Elasticsearch query body
        """
        # -----------------------------------------------------------------------
        # CASE 1: STRUCTURED ONLY - Pure boolean query
        # -----------------------------------------------------------------------
        if intent == "structured":
            return {
                "query": {
                    "bool": {
                        "filter": structured_filters,
                        "must_not": must_not_clauses,
                        "should": should_clauses,
                        "minimum_should_match": 0  # Don't require any should clauses to match
                    }
                },
                "size": k,
                # Exclude heavy embedding field
                "_source": {"excludes": ["embedding"]}
            }

        # =====================================================================
        # TWO-STAGE APPROACH FOR MUST NOT
        # =====================================================================
        # Start with a copy of structured filters for KNN
        filters_for_knn = structured_filters.copy() if structured_filters else []

        # Stage 1: If we have negative features, get valid IDs first
        if must_not_clauses:
            print(f"\n🔧 USING TWO-STAGE APPROACH FOR MUST NOT")

            # Step 1: Get IDs of apartments without excluded features
            valid_ids = self._get_valid_apartment_ids(must_not_clauses)

            if not valid_ids:
                print("❌ No apartments without negative features found")
                return {"hits": {"hits": []}}

            # Step 2: Add ID filter to KNN filters (prepend for priority)
            ids_filter = {
                "terms": {
                    # Limit to reasonable size
                    "apartment_id": valid_ids[:10000]
                }
            }

            filters_for_knn.insert(0, ids_filter)

            print(f"✅ MUST NOT applied via ID filter")
            print(f"📊 Total filters: {len(filters_for_knn)}")
            print(
                f"   First filter (IDs): {len(filters_for_knn[0]['terms']['apartment_id'])} IDs")
            if len(filters_for_knn) > 1:
                print(f"   Second filter: {filters_for_knn[1]}")

        # -----------------------------------------------------------------------
        # KNN BASE CONFIGURATION
        # -----------------------------------------------------------------------
        knn_query = {
            "field": "embedding",
            "query_vector": query_embedding,
            # More candidates for hybrid reranking
            "k": k * 3 if intent == "hybrid" else k,
            "num_candidates": self.KNN_NUM_CANDIDATES,
        }

        # Add filters to KNN if any exist
        if filters_for_knn:
            knn_query["filter"] = {"bool": {"must": filters_for_knn}}
            print(f"✅ KNN MUST filters: {len(filters_for_knn)}")

        # -----------------------------------------------------------------------
        # CASE 2: HYBRID - KNN with post-filter boosting
        # -----------------------------------------------------------------------
        if intent == "hybrid":
            search_body = {
                "knn": knn_query,
                "size": k,
                "_source": {"excludes": ["embedding"]}
            }
            # Add boosting clauses if any exist
            if should_clauses:
                search_body["query"] = {
                    "bool": {
                        "should": should_clauses,
                        "minimum_should_match": 0
                    }
                }
                print(f"✅ Added {len(should_clauses)} boost clauses")

            return search_body

        # -----------------------------------------------------------------------
        # CASE 3: SEMANTIC - Pure KNN with optional boosting
        # -----------------------------------------------------------------------
        search_body = {
            "knn": knn_query,
            "size": k,
            "_source": {"excludes": ["embedding"]}
        }
        # Add boosting clauses if any exist
        if should_clauses:
            search_body["query"] = {
                "bool": {
                    "should": should_clauses,
                    "minimum_should_match": 0
                }
            }
            print(f"✅ Added {len(should_clauses)} boost clauses")

        return search_body
