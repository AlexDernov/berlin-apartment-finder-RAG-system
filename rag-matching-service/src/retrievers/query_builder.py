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

    def __init__(self, es, index_name):
        # Handle data inconsistencies (e.g., 'ubahn' vs 'uban' in indexed data)
        self.FEATURE_ALIASES = {
            'ubahn hub': 'uban hub',  # Map correct spelling → actual indexed value
        }
        self.index_name = index_name
        self.es = es

        # Boost multipliers defining feature importance levels
        self.HIGH_BOOST_MULTIPLIER = 5.0
        self.MEDIUM_BOOST_MULTIPLIER = 2.0

        # KNN configuration
        self.KNN_NUM_CANDIDATES = 300  # Number of candidates retrieved before scoring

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
            filters: Dictionary of parsed structured filters
            feature_weights: Contextual weight per feature (from semantic matcher)
            negative_features: Features that must be strictly excluded
            k: Number of results to return
            intent: Retrieval strategy - "structured", "semantic", or "hybrid"

        Returns:
            Dict[str, Any]: Elasticsearch search body ready for execution
        """

        # -----------------------------------------------------------------------
        # CLAUSE COLLECTORS
        # -----------------------------------------------------------------------

        # MUST conditions (filter context)
        structured_filters: List[Dict[str, Any]] = []

        # SHOULD conditions (boosting context)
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
            negative_features
        )

        # -----------------------------------------------------------------------
        # INTENT-SPECIFIC QUERY CONSTRUCTION
        # -----------------------------------------------------------------------
        return self._build_intent_query(
            intent,
            query_embedding,
            structured_filters,
            must_not_clauses,
            should_clauses,
            k
        )

    def _build_structured_filters(
        self,
        filters: Dict[str, Any],
        structured_filters: List[Dict[str, Any]]
    ) -> None:
        """
        Build structured boolean filters (price, rooms, size, etc.).
        """

        # =================================================================
        # 1. ROOMS FILTER (with tolerance)
        # =================================================================
        if "rooms" in filters:
            structured_filters.append({
                "range": {
                    "rooms": {
                        "gte": filters["rooms"] - 0.5,
                        "lte": filters["rooms"] + 0.5,
                    }
                }
            })
            print(f"✓ Rooms filter: {filters['rooms']} ±0.5")
        # NEU: minimum rooms (ohne exakte Obergrenze)
        elif "rooms__gte" in filters:
            structured_filters.append({
                "range": {
                    "rooms": {
                        "gte": filters["rooms__gte"] - 0.5,
                    }
                }
            })
            print(
                f"✓ Rooms min filter: ≥ {filters['rooms__gte']} (family context)")

        # =================================================================
        # 2. PRICE FILTER (asymmetric tolerance)
        # =================================================================
        if "price__lte" in filters:
            target_price = filters["price__lte"]

            # Asymmetric tolerance:
            # - Upwards: +50€ (strict)
            # - Downwards: -50% (relative)
            up_tolerance = 50.0
            down_tolerance_percent = 0.5

            max_price = target_price + up_tolerance
            min_price = max(0, target_price * down_tolerance_percent)

            structured_filters.append({
                "range": {
                    "price": {
                        "gte": min_price,
                        "lte": max_price
                    }
                }
            })

            print(
                f"✓ Price filter: {target_price}€ "
                f"(tolerance: -{down_tolerance_percent:.0f}% / +{up_tolerance:.0f}€) → "
                f"[{min_price:.0f}€, {max_price:.0f}€]"
            )

            # =================================================================
            # 3. SIZE FILTERS (with tolerance)
            # =================================================================
            if "size__gte" in filters:
                min_size = filters["size__gte"] - 5.0
                structured_filters.append({
                    "range": {
                        "size": {
                            "gte": min_size
                        }
                    }
                })
                print(
                    f"✓ Size min filter: ≥ {filters['size__gte']}sqm (tolerance: -5sqm)"
                )

            if "size__lte" in filters:
                max_size = filters["size__lte"] + 5.0
                structured_filters.append({
                    "range": {
                        "size": {
                            "lte": max_size
                        }
                    }
                })
                print(
                    f"✓ Size max filter: ≤ {filters['size__lte']}sqm (tolerance: +5sqm)"
                )

        # =================================================================
        # 4. FLOOR FILTER
        # =================================================================
        floor_filters = []

        # Minimum floor
        if "floor_min" in filters:
            floor_filters.append({
                "range": {
                    "floor": {
                        "gte": filters["floor_min"]
                    }
                }
            })
            print(f"✓ Floor min filter: ≥ {filters['floor_min']}")

        # Maximum floor
        if "floor_max" in filters:
            floor_filters.append({
                "range": {
                    "floor": {
                        "lte": filters["floor_max"]
                    }
                }
            })
            print(f"✓ Floor max filter: ≤ {filters['floor_max']}")

        # Exact floor (with small tolerance ±1)
        if "floor_exact" in filters:
            floor_filters.append({
                "range": {
                    "floor": {
                        "gte": filters["floor_exact"] - 1,
                        "lte": filters["floor_exact"] + 1
                    }
                }
            })
            print(f"✓ Floor exact filter: {filters['floor_exact']} ±1")

        # Special floors (EG, top, etc.) - exact match
        if "floor" in filters:
            floor_filters.append({
                "term": {"floor": filters["floor"]}
            })
            print(f"✓ Floor special filter: {filters['floor']}")

        # Add all floor filters to structured_filters
        structured_filters.extend(floor_filters)

        # =================================================================
        # 5. APARTMENT TYPE FILTER
        # =================================================================
        if "apt_type" in filters:
            structured_filters.append(
                {"term": {"apt_type": filters["apt_type"]}}
            )
            print(f"✓ Apartment type filter: {filters['apt_type']}")

        # =================================================================
        # 6. FIRST TENANT FILTER
        # =================================================================
        if "first_tenant" in filters:
            structured_filters.append(
                {"term": {"first_tenant": filters["first_tenant"]}}
            )
            print(f"✓ First tenant filter: {filters['first_tenant']}")

        # =================================================================
        # 7. DISTRICT ID FILTER
        # =================================================================
        if "district_id" in filters:
            structured_filters.append(
                {"term": {"district_id": filters["district_id"]}}
            )
            print(f"✓ District ID filter: {filters['district_id']}")

        # =================================================================
        # 8. DISTRICT NAME FILTER
        # =================================================================
        if "district" in filters:
            structured_filters.append(
                {"term": {"district": filters["district"]}}
            )
            print(f"✓ District name filter: {filters['district']}")

        # =================================================================
        # 9. NEIGHBORHOOD FILTER
        # =================================================================
        if "neighborhood" in filters:
            structured_filters.append(
                {"term": {"neighborhood": filters["neighborhood"]}}
            )
            print(f"✓ Neighborhood filter: {filters['neighborhood']}")

        # =================================================================
        # 10. GEO LOCATION FILTER
        # =================================================================
        if "geo_distance" in filters:
            # Example:
            # {"geo_distance": {"distance": "5km", "location": {"lat": ..., "lon": ...}}}
            geo_config = filters["geo_distance"]
            structured_filters.append({
                "geo_distance": {
                    "distance": geo_config.get("distance", "5km"),
                    # Field name in index is "geo"
                    "geo": geo_config["location"]
                }
            })
            print(
                f"✓ Geo distance filter: {geo_config.get('distance')} "
                f"from {geo_config['location']}"
            )

        elif "geo_bounding_box" in filters:
            # Rectangular geographic constraint
            structured_filters.append({
                "geo_bounding_box": {
                    "geo": filters["geo_bounding_box"]
                }
            })
            print("✓ Geo bounding box filter applied")

        # =================================================================
        # 11. COMPLEX LOCATION QUERY (from query_parser)
        # =================================================================
        if "location_query" in filters:
            structured_filters.append(filters["location_query"])
            print("✓ Applied complex location query filter")

    def _build_feature_boosts(
        self,
        filters: Dict[str, Any],
        feature_weights: Dict[str, float],
        should_clauses: List[Dict[str, Any]]
    ) -> None:
        """
        Build feature boosting clauses using contextual weights.
        """

        print("\n⚡ APPLYING CONTEXTUAL WEIGHTS:")

        all_features = []

        if filters.get("district_features_high_boost"):
            all_features.extend(filters["district_features_high_boost"])

        if filters.get("district_features_medium_boost"):
            all_features.extend(filters["district_features_medium_boost"])

        for feature in all_features:

            # Retrieve contextual weight (default = 1.0)
            contextual_weight = feature_weights.get(feature, 1.0)

            # Ignore negligible weights
            if contextual_weight < 0.1:
                print(
                    f"   ⚠️ Skipping {feature} "
                    f"(weight too small: {contextual_weight:.3f})"
                )
                continue

            search_feature = self.FEATURE_ALIASES.get(feature, feature)

            base_boost = self.HIGH_BOOST_MULTIPLIER
            final_boost = base_boost * contextual_weight

            # Clamp boost to prevent extreme scoring effects
            final_boost = min(max(final_boost, 0.1), 10.0)

            should_clauses.append({
                "term": {
                    "district_features": {
                        "value": search_feature,
                        "boost": final_boost
                    }
                }
            })

            print(
                f"   📍 {feature}: base boost {base_boost} × "
                f"weight {contextual_weight:.3f} = {final_boost:.3f}"
            )

        # Logging for visibility
        if filters.get("district_features_high_boost"):
            print(
                f"🔴 HIGH BOOST features: "
                f"{filters['district_features_high_boost']}"
            )

        if filters.get("district_features_medium_boost"):
            print(
                f"🟡 MEDIUM BOOST features: "
                f"{filters['district_features_medium_boost']}"
            )

    def _build_negative_feature_clauses(
        self,
        negative_features: List[str]
    ) -> List[Dict[str, Any]]:
        """
        Build MUST NOT clauses for explicitly excluded district features.
        """

        must_not_clauses = []

        if negative_features:
            print("\n🔧 EXCLUDING SPECIFIED FEATURES:")

            for feature in negative_features:
                if feature and feature.strip():
                    search_feature = self.FEATURE_ALIASES.get(
                        feature.strip(),
                        feature.strip()
                    )

                    must_not_clauses.append({
                        "term": {
                            "district_features": search_feature
                        }
                    }
                    )

                    print(f"   ⛔ Excluding: '{search_feature}'")

            print(f"🔵 Total excluded features: {len(negative_features)}")

        return must_not_clauses

    def _get_valid_apartment_ids(
        self,
        must_not_clauses: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Retrieve apartment IDs that do NOT contain excluded features.

        Used for two-stage filtering when combining KNN
        with strict negative feature blocking.
        """
        print(f"   🔍 self.index_name = {self.index_name}")
        if not must_not_clauses:
            return None

        print("\n🔍 RETRIEVING APARTMENTS WITHOUT NEGATIVE FEATURES:")

        # for clause in must_not_clauses:
        # feature = clause['term']['district_features.keyword']['value']
        #  print(f"   Excluding feature: '{feature}'")

        query = {
            "query": {
                "bool": {
                    "must_not": must_not_clauses
                }
            },
            "_source": ["apartment_id", "district_features"],
            "size": 10000
        }
        print(f"   🔍 must_not_clauses: {must_not_clauses}")  # ← NEU

        try:
            result = self.es.search(index=self.index_name, body=query)
            total = result['hits']['total']['value']
            print(f"   📊 Raw hits from must_not query: {total}")  # ← NEU

            valid_ids = []
            for hit in result['hits']['hits']:
                # ← _id statt _source apartment_id
                valid_ids.append(hit['_id'])

            print(f"   ✅ Valid IDs after check: {len(valid_ids)}")
            return valid_ids if valid_ids else None

        except Exception as e:
            print(f"❌ Error: {e}")
            return None

        '''

        try:
            result = self.es.search(index="apartments_v2", body=query)
            valid_ids = []

            for hit in result['hits']['hits']:
                apt_id = hit['_source']['apartment_id']
                features = hit['_source'].get('district_features', [])

                has_forbidden = False
                for clause in must_not_clauses:
                    # Vorher:
                    # forbidden_feature = clause['term']['district_features.keyword']['value']

                    # Nachher:
                    term = clause['term']['district_features']
                    forbidden_feature = term if isinstance(
                        term, str) else term['value']

                    if forbidden_feature in features:
                        has_forbidden = True
                        break

                if not has_forbidden:
                    valid_ids.append(apt_id)
        

            return valid_ids if valid_ids else None

        except Exception as e:
            print(f"❌ Error retrieving valid IDs: {e}")
            return None'''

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
        Build final Elasticsearch query based on retrieval intent
        (structured, semantic, or hybrid).

        Uses Elasticsearch native KNN for reliable vector scoring.
        """

        # -----------------------------------------------------------------------
        # CASE 1: STRUCTURED SEARCH ONLY
        # -----------------------------------------------------------------------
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

        # -----------------------------------------------------------------------
        # PREPARE FILTERS FOR KNN SEARCH
        # -----------------------------------------------------------------------
        filters_for_knn = structured_filters.copy() if structured_filters else []

        # =====================================================================
        # PRIORISIERE LOCATION-FILTER
        # =====================================================================
        location_filters = []
        other_filters = []

        for f in filters_for_knn:
            filter_str = str(f)
            if ('neighborhood' in filter_str or
                'district' in filter_str or
                    'location_query' in filter_str):
                location_filters.append(f)
                print(f"📍 Location filter detected: {filter_str[:100]}...")
            else:
                other_filters.append(f)

        filters_for_knn = location_filters + other_filters

        if location_filters:
            print(f"✅ Prioritized {len(location_filters)} location filters")

        '''
        # Two-stage approach for strict MUST NOT handling
        if must_not_clauses:
            print("\n🔧 USING TWO-STAGE APPROACH FOR MUST NOT")
            valid_ids = self._get_valid_apartment_ids(must_not_clauses)

            if valid_ids is None:
                print("⚠️ No valid IDs found - searching without negative filter")
            elif len(valid_ids) == 0:
                print("❌ No apartments without negative features found")
                return {"query": {"match_none": {}}, "size": 0}
            else:
                ids_filter = {"terms": {"apartment_id": valid_ids[:10000]}}

                # ── NEU: Nur ids_filter hinzufügen wenn auch andere Filter vorhanden ──
                if location_filters or other_filters:
                    filters_for_knn = location_filters + \
                        [ids_filter] + other_filters
                else:
                    # Kein anderer Filter → ids_filter als post_filter übergeben
                    filters_for_knn = [ids_filter]
                # ─────────────────────────────────────────────────────────────────────

                print("✅ MUST NOT applied via ID filter")
                print(f"📊 Total filters applied: {len(filters_for_knn)}")'''

        # -----------------------------------------------------------------------
        # PREPARE KNN QUERY
        # -----------------------------------------------------------------------
        if hasattr(query_embedding, 'tolist'):
            query_vector = query_embedding.tolist()
        else:
            query_vector = list(query_embedding)

        # -----------------------------------------------------------------------
        # HYBRID OR PURE SEMANTIC SEARCH (OpenSearch 2.x KNN Syntax)
        # -----------------------------------------------------------------------
        if should_clauses and filters_for_knn:

            only_ids_filter = (
                len(filters_for_knn) == 1 and
                'terms' in filters_for_knn[0] and
                'apartment_id' in filters_for_knn[0].get('terms', {})
            )
            # Boosts aufbauen (für beide Fälle gleich)
            functions = []
            for clause in should_clauses:
                term_dict = clause["term"]["district_features"]
                boost_value = term_dict.get("boost", 1.0) if isinstance(
                    term_dict, dict) else 1.0
                feature_value = term_dict["value"] if isinstance(
                    term_dict, dict) else term_dict
                function_clause = {
                    "term": {
                        "district_features": feature_value
                    }
                }
                functions.append({
                    "filter": function_clause,
                    "weight": boost_value
                })

            if only_ids_filter:
                # Nur IDs + Boosts → KNN frei, IDs in base.py filtern
                search_body = {
                    "query": {
                        "function_score": {
                            "query": {
                                "knn": {
                                    "embedding": {
                                        "vector": query_vector,
                                        "k": k * 10,
                                    }
                                }
                            },
                            "functions": functions,
                            "boost_mode": "multiply",
                            "score_mode": "sum"
                        }
                    },
                    "size": k * 10,
                    "_source": {"excludes": ["embedding"]},
                    "_forbidden_features": [
                        c['term']['district_features'] if isinstance(c['term']['district_features'], str)
                        else c['term']['district_features']['value']
                        for c in must_not_clauses
                    ]
                }
            else:
                # Boosts + strukturelle Filter + KNN
                search_body = {
                    "query": {
                        "function_score": {
                            "query": {
                                "bool": {
                                    "must": {
                                        "knn": {
                                            "embedding": {
                                                "vector": query_vector,
                                                "k": k * 3,
                                            }
                                        }
                                    },
                                    "filter": filters_for_knn
                                }
                            },
                            "functions": functions,
                            "boost_mode": "multiply",
                            "score_mode": "sum"
                        }
                    },
                    "size": k,
                    "_source": {"excludes": ["embedding"]}
                }

        elif should_clauses:
            # CASE: Boosts + KNN (ohne Filter)
            functions = []
            for clause in should_clauses:
                term_dict = clause["term"]["district_features"]
                boost_value = term_dict.get("boost", 1.0) if isinstance(
                    term_dict, dict) else 1.0
                feature_value = term_dict["value"] if isinstance(
                    term_dict, dict) else term_dict
                functions.append({
                    "filter": {"term": {"district_features": feature_value}},
                    "weight": boost_value
                })

            search_body = {
                "query": {
                    "function_score": {
                        "query": {
                            "knn": {
                                "embedding": {
                                    "vector": query_vector,
                                    "k": k * 3,
                                }
                            }
                        },
                        "functions": functions,
                        "boost_mode": "multiply",
                        "score_mode": "sum"
                    }
                },
                "size": k,
                "_source": {"excludes": ["embedding"]}
            }

        elif filters_for_knn:
            # CASE: Filter + KNN (ohne Boosts)
            only_ids_filter = (
                len(filters_for_knn) == 1 and
                'terms' in filters_for_knn[0] and
                'apartment_id' in filters_for_knn[0].get('terms', {})
            )

            if only_ids_filter:
                search_body = {
                    "query": {
                        "knn": {
                            "embedding": {
                                "vector": query_vector,
                                "k": k * 10,
                            }
                        }
                    },
                    "size": k * 10,
                    "_source": {"excludes": ["embedding"]},
                    "_forbidden_features": [
                        c['term']['district_features'] if isinstance(c['term']['district_features'], str)
                        else c['term']['district_features']['value']
                        for c in must_not_clauses
                    ]
                }
            else:
                search_body = {
                    "query": {
                        "bool": {
                            "must": {
                                "knn": {
                                    "embedding": {
                                        "vector": query_vector,
                                        "k": k * 3,
                                    }
                                }
                            },
                            "filter": filters_for_knn
                        }
                    },
                    "size": k,
                    "_source": {"excludes": ["embedding"]}
                }

        else:
            # CASE: Nur KNN
            search_body = {
                "query": {
                    "knn": {
                        "embedding": {
                            "vector": query_vector,
                            "k": k * 3,
                        }
                    }
                },
                "size": k,
                "_source": {"excludes": ["embedding"]}
            }

        if must_not_clauses:
            valid_ids = self._get_valid_apartment_ids(must_not_clauses)
            if valid_ids:
                ids_filter = {"ids": {"values": valid_ids[:10000]}}
                filters_for_knn = location_filters + \
                    [ids_filter] + other_filters
                print("✅ MUST NOT applied via _id filter")
                print(f"📊 Total filters applied: {len(filters_for_knn)}")
        print(
            f"🔍 FINAL SEARCH BODY: {json.dumps(search_body, indent=2)[:500]}")
        return search_body
