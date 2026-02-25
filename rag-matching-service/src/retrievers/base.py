"""
Base ApartmentRetriever class that orchestrates all retrieval components.

This module serves as the main entry point for apartment retrieval, coordinating:
- Configuration loading
- Query parsing
- Semantic feature matching
- Elasticsearch query building
- Result formatting
"""
from elasticsearch import Elasticsearch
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

    def __init__(
        self,
        es_host: str = "http://localhost:9200",
        feature_to_embedding: Optional[Dict[str, np.ndarray]] = None,
        config_path: str = "config",
    ):
        """
        Initialize the ApartmentRetriever with all necessary components.

        Args:
            es_host: Elasticsearch host URL
            feature_to_embedding: Optional pre-computed feature embeddings
            config_path: Path to configuration files relative to project root
        """
        # -------------------------------------------------------------------------
        # Initialize Core Services
        # -------------------------------------------------------------------------
        # Elasticsearch client for executing searches
        self.es = Elasticsearch(es_host)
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
        self.query_builder = QueryBuilder(self.es)
        # Formats search results for API response
        self.result_formatter = ResultFormatter()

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
        entire retrieval pipeline from query processing to result formatting.

        Args:
            query: Natural language search query (e.g., "quiet 2-room apartment near U-Bahn for max 1500€")
            k: Number of results to return
            filters: Optional pre-parsed filters to override or augment query parsing

        Returns:
            List[Dict[str, Any]]: List of formatted apartment results, each containing
                                 apartment details and relevance scores

        Retrieval Pipeline Steps:
            1. Embed the user query into a vector
            2. Parse natural language query into structured filters
            3. Merge with any externally provided filters
            4. Match district features semantically
            5. Determine retrieval intent (structured / semantic / hybrid)
            6. Build Elasticsearch query (including KNN for embeddings)
            7. Execute search and format results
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
            query, parsed_filters
        )

        # -------------------------------------------------------------------------
        # Step 5: Detect Query Intent
        # -------------------------------------------------------------------------
        # Determine whether to use structured, semantic, or hybrid retrieval
        intent = self._detect_query_intent(parsed_filters)

        # -------------------------------------------------------------------------
        # Step 6: Build Elasticsearch Query
        # -------------------------------------------------------------------------
        # Construct the appropriate query based on intent
        search_body = self.query_builder.build_search_query(
            query_embedding=query_embedding,
            filters=parsed_filters,
            feature_weights=feature_weights,
            negative_features=negative_features,
            k=k,
            intent=intent
        )

        # -------------------------------------------------------------------------
        # Step 7: Execute Search
        # -------------------------------------------------------------------------
        # Run the query against Elasticsearch
        response = self.es.search(index=self.index_name, **search_body)

        # -------------------------------------------------------------------------
        # Step 8: Format Results
        # -------------------------------------------------------------------------
        # Transform raw Elasticsearch hits into clean API response format
        return self.result_formatter.format_results(response, k)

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
            "first_tenant", "floor__gte", "apt_type", "district", "neighborhood"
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
