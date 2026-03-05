"""
Base retriever class for apartment search using hybrid retrieval strategies.
Integrates structured filtering with semantic search capabilities.
"""
from elasticsearch import Elasticsearch
from opensearchpy import OpenSearch
import numpy as np
from typing import Any, Dict, List, Optional
from pathlib import Path
# Import local modules
from src.utils.similarity import cosine_similarity
from src.embedding_service import EmbeddingService
from .result_formatter import ResultFormatter
from .query_builder import QueryBuilder
from .apartment_type_detector import ApartmentTypeDetector
from .feature_matcher import FeatureMatcher
from .query_parser import QueryParser
from .config_loader import ConfigLoader
import os


class ApartmentRetriever:
    """
    ApartmentRetriever encapsulates all logic to retrieve apartments from Elasticsearch
    using a hybrid of structured filters and semantic search via embeddings.

    This is the main orchestration class that coordinates all components of the retrieval
    pipeline: query parsing, feature matching, embedding generation, query building,
    and result formatting.

    Features include:
        - Semantic matching for district-level features
        - Natural language parsing for filters (rooms, price, size, apartment type)
        - Dynamic apartment type detection
        - KNN, semantic, or hybrid Elasticsearch queries
        - Smart blocking rules for incompatible feature categories
        - Debug utilities for search and filter evaluation

    The retrieval pipeline follows these steps:
        1. Embed the user query
        2. Parse natural language into structured filters
        3. Match district features semantically
        4. Determine retrieval intent
        5. Build and execute Elasticsearch query
        6. Format and return results
    """
    from dotenv import load_dotenv
    load_dotenv()

    def __init__(
        self,
        es_host: str = None,
        es_auth: tuple = None,
        feature_to_embedding=None,
        config_path: str = "config",
    ):
        access_key = os.getenv("ACCESS_KEY")
        access_secret = os.getenv("ACCESS_SECRET")
        cluster_url = os.getenv("CLUSTER_URL")

        # Credentials aus .env falls nicht explizit übergeben
        if es_host is None:
            es_host = f"https://{os.getenv('CLUSTER_URL')}"
        if es_auth is None:
            es_auth = (os.getenv("ACCESS_KEY"), os.getenv("ACCESS_SECRET"))

        self.es = OpenSearch(
            hosts=[{"host": cluster_url, "port": 443}],  # ← explizit Port 443
            http_auth=(access_key, access_secret),
            use_ssl=True,
            verify_certs=False,
            ssl_assert_hostname=False,
            ssl_show_warn=False,
            timeout=30,
        )
        # Embedding service for converting text to vector representations
        self.embedder = EmbeddingService()
        # Feature embeddings (either provided or loaded later)
        self.feature_to_embedding = feature_to_embedding or {}
        # Elasticsearch index name where apartment data is stored
        self.index_name = "apartments_v2"

        # -------------------------------------------------------------------------
        # Resolve Configuration Paths
        # -------------------------------------------------------------------------
        # Get project root directory (assumes this file is in app/retrieval/)
        BASE_DIR = Path(__file__).resolve().parent.parent.parent
        self.config_path = BASE_DIR / config_path

        # Initialize configuration loader
        self.config_loader = ConfigLoader(self.config_path, self.embedder)

        # Load all configurations
        self._load_configurations()

        # -------------------------------------------------------------------------
        # Initialize Helper Components
        # -------------------------------------------------------------------------
        # Detects apartment type (e.g., "2-room apartment") from natural language
        self.apartment_type_detector = ApartmentTypeDetector(
            self.embedder, cosine_similarity)
        # Parses natural language queries into structured filters
        self.query_parser = QueryParser(
            self.berlin_neighborhoods,
            self.berlin_districts,
            self.apartment_type_detector
        )
        # Matches district features semantically based on query context
        self.feature_matcher = FeatureMatcher(
            self.embedder,
            self.feature_to_embedding,
            self.FEATURE_POLARITY,
            self.feature_categories,
            self.category_embeddings,
            cosine_similarity,
            self.config_path
        )
        # Builds Elasticsearch queries based on intent and filters
        self.query_builder = QueryBuilder(
            es=self.es, index_name=self.index_name)
        # Formats search results for API response
        self.result_formatter = ResultFormatter(use_local_ranking=True)

        # Log configuration loading summary
        print(
            f"✅ Configs loaded: {len(self.FEATURE_POLARITY)} polarities, "
            f"{len(self.feature_categories_raw)} categories, "
            f"{len(self.berlin_districts)} districts, "
            f"{len(self.berlin_neighborhoods)} neighborhoods"
        )

    def _load_configurations(self) -> None:
        """
        Load all configuration files using ConfigLoader.

        Loads:
            - Feature polarity (positive/negative/neutral)
            - Feature categories (groupings of related features)
            - District mappings (Berlin districts and neighborhoods)

        These configurations are essential for semantic feature matching
        and query parsing.
        """
        # Load feature polarity and categories
        self.FEATURE_POLARITY = self.config_loader.load_feature_polarity()
        self.feature_categories_raw = self.config_loader.load_feature_categories()

        # Load district mappings
        district_data = self.config_loader.load_district_mappings()
        self.berlin_districts = district_data["districts"]
        self.berlin_neighborhoods = district_data["neighborhoods"]

        # Build feature categories with embeddings for semantic matching
        self.feature_categories, self.category_embeddings = self.config_loader.build_feature_categories(
            self.feature_categories_raw
        )

    # -------------------------------------------------------------------------
    # MAIN RETRIEVAL PIPELINE
    # -------------------------------------------------------------------------

    def retrieve(
        self,
        query: str,
        k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Main retrieval method combining structured filters and semantic search.

        This is the primary entry point for apartment search. It orchestrates the
        entire retrieval pipeline from query processing to result formatting,
        including validation that results actually match the query filters.

        Args:
            query: Natural language search query (e.g., "quiet 2-room apartment near U-Bahn for max 1500€")
            k: Number of results to return
            filters: Optional pre-parsed filters to override or augment query parsing

        Returns:
            List[Dict[str, Any]]: List of formatted apartment results, each containing
                                 apartment details and relevance scores.
                                 Returns empty list if no apartments match the filters.

        Retrieval Pipeline Steps:
            1. Embed the user query into a vector
            2. Parse natural language query into structured filters
            3. Merge with any externally provided filters
            4. Match district features semantically
            5. Determine retrieval intent (structured / semantic / hybrid)
            6. Build Elasticsearch query (including KNN for embeddings)
            7. Execute search
            8. Validate results against original filters
            9. Format and return results
        """
        # -------------------------------------------------------------------------
        # Step 1: Generate Query Embedding
        # -------------------------------------------------------------------------
        # Convert natural language query to vector representation
        query_embedding = self.embedder.embed_text(query)

        # -------------------------------------------------------------------------
        # Step 2: Parse Query into Structured Filters
        # -------------------------------------------------------------------------
        # Extract filters like price, rooms, location from natural language
        parsed_filters = self.query_parser.parse_query_for_filters(query)

        # -------------------------------------------------------------------------
        # Step 3: Merge External Filters
        # -------------------------------------------------------------------------
        # Override or augment parsed filters with explicitly provided ones
        if filters:
            for key, value in filters.items():
                if value is not None:
                    parsed_filters[key] = value

        # -------------------------------------------------------------------------
        # Step 4: Semantic Feature Matching
        # -------------------------------------------------------------------------
        # Match district features mentioned in query to our feature database
        # Returns:
        #   - parsed_filters: Updated with matched features
        #   - feature_weights: Contextual weights for each matched feature
        #   - negative_features: Features to explicitly exclude
        parsed_filters, feature_weights, negative_features = self.feature_matcher.match_district_features_semantic(
            query, parsed_filters)
        self.last_feature_weights = feature_weights
        # -------------------------------------------------------------------------
        # Step 5: Determine Query Intent
        # -------------------------------------------------------------------------
        # Determine whether to use structured, semantic, or hybrid retrieval
        intent = self._detect_query_intent(parsed_filters)

        # Check if semantic features are present in the query
        has_semantic = any(key in parsed_filters for key in [
                           "district_features_high_boost", "district_features_medium_boost", "district_features_negative"])

        # -------------------------------------------------------------------------
        # Step 6: Build Elasticsearch Query
        # -------------------------------------------------------------------------
        # Construct the appropriate query based on intent
        # Request more results than needed for better local ranking
        search_body = self.query_builder.build_search_query(
            query_embedding=query_embedding,
            filters=parsed_filters,
            feature_weights=feature_weights,
            negative_features=negative_features,
            k=k * 10,  # Retrieve more results for better local re-ranking
            intent=intent,
        )

        # -------------------------------------------------------------------------
        # Step 7: Execute Search
        # -------------------------------------------------------------------------
        # Run the query against Elasticsearch
        response = self.es.search(index=self.index_name, body={
            k: v for k, v in search_body.items() if not k.startswith("_")  # _valid_ids raus
        })

        # -------------------------------------------------------------------------
        # Step 8: Validate Results Against Filters
        # -------------------------------------------------------------------------
        # Check if Elasticsearch returned any results

        valid_ids = search_body.get("_valid_ids", [])

        if valid_ids:
            all_hits = response.get("hits", {}).get("hits", [])
            filtered_hits = [
                h for h in all_hits
                if h.get("_id") in set(valid_ids)
            ]
            print(
                f"   🔍 Post-filter: {len(all_hits)} → {len(filtered_hits)} apartments")
            response["hits"]["hits"] = filtered_hits[:k * 2]
            response["hits"]["total"]["value"] = len(filtered_hits)

        total_hits = response.get("hits", {}).get("total", {}).get("value", 0)

        if total_hits == 0:
            print(f"\n❌ No apartments found matching the filters.")
            print(
                f"   Applied filters: {self._format_filters_for_display(parsed_filters)}")
            print(
                f"   Try broadening your search criteria (higher price, different room count, etc.)")
            return []

        # -------------------------------------------------------------------------
        # Step 9: Format Results with Local Ranking
        # -------------------------------------------------------------------------
        # Apply local ranking to better sort results based on structured filters
        results = self.result_formatter.format_results(
            response,
            k=k,
            query_filters=parsed_filters,  # Pass filters for local ranking
            es_scores_available=has_semantic
        )

        # -------------------------------------------------------------------------
        # Step 10: Final Validation of Top Results
        # -------------------------------------------------------------------------
        # Even if Elasticsearch returned results, we need to verify they actually
        # match the filters (important for edge cases with unrealistic constraints)
        if not results:
            print(f"\n❌ After local ranking: No apartments found.")
            return []

        # Check if the top results violate any critical filters
        # This catches cases where Elasticsearch returns results that don't match
        # the filters (e.g., 1-room apartments for a 5-room query)
        filter_violations = self._check_filter_violations(
            results[0], parsed_filters)

        if filter_violations:
            print(f"\n⚠️  Warning: The returned apartments do not match your filters!")
            print(f"   Violated filters: {filter_violations}")
            print(
                f"   This means: No apartments in the database match your search criteria.")
            print(
                f"   Suggested: Loosen your filters (e.g., higher price, different room count)")
            return []

        return results

    def _format_filters_for_display(self, filters: Dict[str, Any]) -> str:
        """
        Format filters for user-friendly display in messages.

        Args:
            filters: Dictionary of parsed filters

        Returns:
            str: Formatted filter string for display
        """
        filter_strings = []

        # Room filter
        if 'rooms' in filters:
            filter_strings.append(f"{filters['rooms']} rooms")

        # Price filters (with tolerance indication)
        if 'price__lte' in filters:
            filter_strings.append(f"max €{filters['price__lte']}")
        if 'price__gte' in filters:
            filter_strings.append(f"min €{filters['price__gte']}")

        # Size filters
        if 'size__gte' in filters:
            filter_strings.append(f"min {filters['size__gte']}m²")
        if 'size__lte' in filters:
            filter_strings.append(f"max {filters['size__lte']}m²")

        # Floor filter
        if 'floor' in filters:
            filter_strings.append(f"floor: {filters['floor']}")

        # Apartment type filter
        if 'apt_type' in filters:
            filter_strings.append(f"type: {filters['apt_type']}")

        # First tenant filter
        if 'first_tenant' in filters:
            filter_strings.append("first tenant only")

        # Location filters
        if 'district' in filters:
            filter_strings.append(f"district: {filters['district']}")
        if 'neighborhood' in filters:
            filter_strings.append(f"neighborhood: {filters['neighborhood']}")
        if 'district_id' in filters:
            filter_strings.append(f"district ID: {filters['district_id']}")

        # Geo filter
        if 'geo_distance' in filters:
            geo = filters['geo_distance']
            dist = geo.get('distance', '3km')
            filter_strings.append(f"within {dist} of specified location")

        return ", ".join(filter_strings) if filter_strings else "no filters"

    def _check_filter_violations(self, apartment: Dict[str, Any], filters: Dict[str, Any]) -> List[str]:
        """
        Check if an apartment violates any critical filters.

        This is a safety check to ensure that returned results actually match
        the user's query filters. It's especially important for edge cases
        where Elasticsearch might return results that don't satisfy all filters.

        Args:
            apartment: Apartment data dictionary
            filters: Original query filters

        Returns:
            List[str]: List of violated filter descriptions (empty if all satisfied)
        """
        violations = []

        # =================================================================
        # 1. ROOMS FILTER CHECK (with ±0.5 tolerance)
        # =================================================================
        if 'rooms' in filters:
            expected = filters['rooms']
            actual = apartment.get('rooms')
            if actual is not None:
                if actual < expected - 0.5 or actual > expected + 0.5:
                    violations.append(
                        f"rooms: {actual} instead of {expected} (±0.5)")

        # =================================================================
        # 2. PRICE FILTERS CHECK
        # =================================================================
        if 'price__lte' in filters:
            max_price = filters['price__lte']
            actual = apartment.get('price')
            if actual is not None:
                min_allowed = max(0, max_price * 0.5)  # 50% vom Zielpreis
                max_allowed = max_price + 50  # +50€
                if actual < min_allowed:
                    violations.append(
                        f"price: €{actual} below allowed range (min €{min_allowed:.0f})")
                if actual > max_allowed:
                    violations.append(
                        f"price: €{actual} above allowed range (max €{max_allowed:.0f})")

        if 'price__gte' in filters:
            min_price = filters['price__gte']
            actual = apartment.get('price')
            if actual is not None and actual < min_price:
                violations.append(f"price: €{actual} below min €{min_price}")
        # =================================================================
        # 3. SIZE FILTERS CHECK (with 5m² tolerance)
        # =================================================================
        if 'size__gte' in filters:
            min_size = filters['size__gte']
            actual = apartment.get('size')
            if actual is not None and actual < min_size - 5.0:  # More than 5m² under minimum
                violations.append(
                    f"size: {actual}m² below min {min_size}m² by {min_size - actual:.0f}m²")

        if 'size__lte' in filters:
            max_size = filters['size__lte']
            actual = apartment.get('size')
            if actual is not None and actual > max_size + 5.0:  # More than 5m² over maximum
                violations.append(
                    f"size: {actual}m² exceeds max {max_size}m² by {actual - max_size:.0f}m²")

        # =================================================================
        # 4. FLOOR FILTER CHECK (exact match)
        # =================================================================
        floor = apartment.get('floor')
        floor_numeric = int(floor) if floor and str(floor).isdigit() else None

        # Minimum floor
        if 'floor_min' in filters and floor_numeric:
            min_floor = filters['floor_min']
            if floor_numeric < min_floor:
                violations.append(
                    f"floor: {floor_numeric} below minimum {min_floor}")

        # Maximum floor
        if 'floor_max' in filters and floor_numeric:
            max_floor = filters['floor_max']
            if floor_numeric > max_floor:
                violations.append(
                    f"floor: {floor_numeric} above maximum {max_floor}")

        # Exact floor (with tolerance ±1)
        if 'floor_exact' in filters and floor_numeric:
            exact = filters['floor_exact']
            if floor_numeric < exact - 1 or floor_numeric > exact + 1:
                violations.append(
                    f"floor: {floor_numeric} outside expected range {exact}±1")

        # Special floor
        if 'floor' in filters and floor:
            expected = filters['floor']
            if str(floor).lower() != expected.lower():
                # Check for similar meanings
                if (expected in ['top', 'penthouse', 'dachgeschoss'] and
                        floor in ['top', 'penthouse', 'dachgeschoss', 'DG']):
                    pass  # OK - similar
                elif (expected in ['eg', 'erdgeschoss', 'ground'] and
                      floor in ['eg', 'erdgeschoss', 'ground floor', 'EG']):
                    pass  # OK - similar
                else:
                    violations.append(f"floor: {floor} instead of {expected}")

        # =================================================================
        # 5. APARTMENT TYPE FILTER CHECK
        # =================================================================
        if 'apt_type' in filters:
            expected = filters['apt_type']
            actual = apartment.get('apt_type')
            if actual is not None and actual != expected:
                violations.append(f"type: {actual} instead of {expected}")

        # =================================================================
        # 6. FIRST TENANT FILTER CHECK
        # =================================================================
        if 'first_tenant' in filters:
            expected = filters['first_tenant']
            actual = apartment.get('first_tenant')
            if actual is not None and str(actual).lower() != str(expected).lower():
                violations.append(
                    f"first tenant: {actual} instead of {expected}")

        # =================================================================
        # NEIGHBORHOOD FILTER CHECK (STRENG!)
        # =================================================================
        if 'neighborhood' in filters:
            expected = filters['neighborhood']
            actual = apartment.get('neighborhood')
            if actual and actual != expected:
                violations.append(
                    f"neighborhood: {actual} instead of {expected}")
                print(f"⚠️ STRICT FILTER: Expected {expected}, got {actual}")

        # =================================================================
        # 7. DISTRICT FILTERS CHECK
        # =================================================================
        if 'district' in filters:
            expected = filters['district']
            actual = apartment.get('district')
            if actual is not None and actual != expected:
                violations.append(f"district: {actual} instead of {expected}")

        if 'district_id' in filters:
            expected = filters['district_id']
            actual = apartment.get('district_id')
            if actual is not None and actual != expected:
                violations.append(
                    f"district ID: {actual} instead of {expected}")

        # =================================================================
        # 8. GEO FILTER CHECK (simplified - checks if geo data exists)
        # =================================================================
        if 'geo_distance' in filters and not apartment.get('geo'):
            violations.append("geo location: missing geo data")

        return violations

    # -------------------------------------------------------------------------
    # QUERY INTENT DETECTION
    # -------------------------------------------------------------------------

    def _detect_query_intent(self, filters: Dict[str, Any]) -> str:
        """
        Determine the appropriate retrieval strategy based on filter types.

        The intent determines how the query will be executed:
            - "structured": Only boolean filters (price, rooms, etc.) → Use filter-only query
            - "semantic": Only district features → Use pure KNN search
            - "hybrid": Both filter types → Use KNN with post-filtering
            - "semantic" (default): Fallback when no clear intent

        Args:
            filters: Dictionary of parsed filters from query

        Returns:
            str: Retrieval strategy - "structured", "semantic", or "hybrid"
        """
        # Define which filter keys belong to each category
        structured_keys = [
            "rooms", "price__lte", "price__gte", "size__lte", "size__gte",
            "first_tenant", "floor", "apt_type", "district", "neighborhood",
            "district_id", "geo_distance", "geo_bounding_box"
        ]
        semantic_keys = [
            "district_features_high_boost",
            "district_features_medium_boost",
            "district_features_negative",
        ]
        # Check which types of filters are present
        has_structured = any(key in filters for key in structured_keys)
        has_semantic = any(key in filters for key in semantic_keys)

        # Determine intent based on filter presence
        if has_structured and not has_semantic:
            return "structured"      # Only numeric/categorical filters
        if has_semantic and not has_structured:
            return "semantic"        # Only district features
        if has_structured and has_semantic:
            return "hybrid"          # Both types present

        # Default to semantic search when no clear intent is detected
        return "semantic"
