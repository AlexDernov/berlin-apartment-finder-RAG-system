"""
Base ApartmentRetriever class that orchestrates all retrieval components.

This module serves as the main entry point for apartment retrieval, coordinating:
- Configuration loading
- Query parsing
- Semantic feature matching
- Elasticsearch query building
- Result formatting
"""


from src.utils.similarity import cosine_similarity
from src.embedding_service import EmbeddingService
from .result_formatter import ResultFormatter
from .query_builder import QueryBuilder
from .apartment_type_detector import ApartmentTypeDetector
from .feature_matcher import FeatureMatcher
from .query_parser import QueryParser
from .config_loader import ConfigLoader
from elasticsearch import Elasticsearch
import numpy as np
from typing import Any, Dict, List, Optional
from pathlib import Path

# Local imports from within the retrievers package

# Imports from other packages


class ApartmentRetriever:
    """
    ApartmentRetriever encapsulates all logic to retrieve apartments from Elasticsearch
    using a hybrid of structured filters and semantic search via embeddings.

    Features include:
        - Semantic matching for district-level features
        - Natural language parsing for filters (rooms, price, size, apartment type)
        - Dynamic apartment type detection
        - KNN, semantic, or hybrid Elasticsearch queries
        - Smart blocking rules for incompatible feature categories
        - Debug utilities for search and filter evaluation
    """

    def __init__(
        self,
        es_host: str = "http://localhost:9200",
        feature_to_embedding: Optional[Dict[str, np.ndarray]] = None,
        config_path: str = "config",
    ):
        # -------------------------
        # Initialize Elasticsearch client & embedder
        # -------------------------
        self.es = Elasticsearch(es_host)
        self.embedder = EmbeddingService()
        self.feature_to_embedding = feature_to_embedding or {}
        self.index_name = "apartments_v2"

        # -------------------------
        # Resolve project root & configuration paths
        # -------------------------
        BASE_DIR = Path(__file__).resolve().parent.parent.parent
        self.config_path = BASE_DIR / config_path

        # Initialize configuration loader
        self.config_loader = ConfigLoader(self.config_path, self.embedder)

        # Load all configurations
        self._load_configurations()

        # Initialize helper components
        self.apartment_type_detector = ApartmentTypeDetector(
            self.embedder, cosine_similarity)
        self.query_parser = QueryParser(
            self.berlin_neighborhoods,
            self.berlin_districts,
            self.apartment_type_detector
        )
        self.feature_matcher = FeatureMatcher(
            self.embedder,
            self.feature_to_embedding,
            self.FEATURE_POLARITY,
            self.feature_categories,
            self.category_embeddings,
            cosine_similarity
        )
        self.query_builder = QueryBuilder()
        self.result_formatter = ResultFormatter()

        print(
            f"✅ Configs loaded: {len(self.FEATURE_POLARITY)} polarities, "
            f"{len(self.feature_categories_raw)} categories, "
            f"{len(self.berlin_districts)} districts, "
            f"{len(self.berlin_neighborhoods)} neighborhoods"
        )

    def _load_configurations(self) -> None:
        """Load all configurations using ConfigLoader."""
        # Load feature polarity and categories
        self.FEATURE_POLARITY = self.config_loader.load_feature_polarity()
        self.feature_categories_raw = self.config_loader.load_feature_categories()

        # Load district mappings
        district_data = self.config_loader.load_district_mappings()
        self.berlin_districts = district_data["districts"]
        self.berlin_neighborhoods = district_data["neighborhoods"]

        # Build feature categories with embeddings
        self.feature_categories, self.category_embeddings = self.config_loader.build_feature_categories(
            self.feature_categories_raw
        )

    # -------------------------------------------------------------------------
    # MAIN RETRIEVAL
    # -------------------------------------------------------------------------

    def retrieve(
        self,
        query: str,
        k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Main retrieval method combining structured filters and semantic search.

        Steps:
            1. Embed the user query
            2. Parse natural language query into structured filters
            3. Merge with any externally provided filters
            4. Match district features semantically
            5. Determine retrieval intent (structured / semantic / hybrid)
            6. Build Elasticsearch query (including KNN for embeddings)
            7. Execute search and format results
        """
        # 1️⃣ Generate embedding
        query_embedding = self.embedder.embed_text(query)

        # 2️⃣ Parse query into structured filters
        parsed_filters = self.query_parser.parse_query_for_filters(query)

        # 3️⃣ Merge external filters
        if filters:
            for key, value in filters.items():
                if value is not None:
                    parsed_filters[key] = value

        # 4️⃣ Match district features semantically
        parsed_filters = self.feature_matcher.match_district_features_semantic(
            query, parsed_filters
        )

        # 5️⃣ Determine query intent
        intent = self._detect_query_intent(parsed_filters)

        # 6️⃣ Build Elasticsearch query
        search_body = self.query_builder.build_search_query(
            query_embedding=query_embedding,
            filters=parsed_filters,
            k=k,
            intent=intent
        )

        # 7️⃣ Execute search
        response = self.es.search(index=self.index_name, **search_body)

        # 8️⃣ Post-process and return top k results
        return self.result_formatter.format_results(response, k)

    # -------------------------------------------------------------------------
    # QUERY INTENT DETECTION
    # -------------------------------------------------------------------------

    def _detect_query_intent(self, filters: Dict[str, Any]) -> str:
        """
        Determine retrieval strategy based on filter keys:
            - "structured" → only numeric / categorical filters
            - "semantic" → only district feature filters
            - "hybrid" → both
        """
        structured_keys = [
            "rooms", "price__lte", "price__gte", "size__lte", "size__gte",
            "first_tenant", "floor__gte", "apt_type", "district", "neighborhood"
        ]
        semantic_keys = [
            "district_features_high_boost",
            "district_features_medium_boost",
            "district_features_negative",
        ]

        has_structured = any(key in filters for key in structured_keys)
        has_semantic = any(key in filters for key in semantic_keys)

        if has_structured and not has_semantic:
            return "structured"
        if has_semantic and not has_structured:
            return "semantic"
        if has_structured and has_semantic:
            return "hybrid"
        return "semantic"  # default fallback
