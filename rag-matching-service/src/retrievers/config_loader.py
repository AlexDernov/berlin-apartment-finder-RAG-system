"""
Configuration loader for ApartmentRetriever.
Handles loading of JSON configuration files and building feature category embeddings.
This module centralizes all configuration management for the retrieval system.
"""
import json
from pathlib import Path
from typing import Dict, List, Any, Tuple
import numpy as np
from ..embedding_service import EmbeddingService


class ConfigLoader:
    """
    Loads and manages configuration files for the ApartmentRetriever.

    This class is responsible for reading all JSON configuration files from the
    config directory and preparing them for use by other components. It also
    handles the generation of category embeddings for semantic matching.

    Handles:
        - Feature polarity loading (which features are positive/negative)
        - Feature categories loading (grouping of related features)
        - District mappings loading (Berlin districts and neighborhoods)
        - Building category embeddings (for semantic feature matching)

    The class follows a simple, focused design - each configuration type has
    its own dedicated loading method.
    """

    def __init__(self, config_path: Path, embedder: EmbeddingService):
        """
        Initialize the ConfigLoader with paths and required services.

        Args:
            config_path: Path to the configuration directory containing JSON files
            embedder: EmbeddingService instance for generating text embeddings
                     (used for category embeddings)
        """
        self.config_path = config_path
        self.embedder = embedder

        # Validate that config directory exists
        if not config_path.exists():
            raise FileNotFoundError(
                f"Configuration directory not found: {config_path}")

    def load_feature_polarity(self) -> Dict[str, str]:
        """
        Load feature polarity from JSON configuration.

        Feature polarity defines whether a feature is considered positive
        (something users want) or negative (something users want to avoid).

        Returns:
            Dict[str, str]: Mapping of feature names to polarity values
                           - "positive": Feature is desirable
                           - "negative": Feature should be avoided

        Example:
            {
                "quiet": "positive",
                "active nightlife": "negative",
                "family-friendly": "positive"
            }

        Raises:
            FileNotFoundError: If feature_polarity.json doesn't exist
            json.JSONDecodeError: If JSON is malformed
        """
        polarity_path = self.config_path / "feature_polarity.json"

        with open(polarity_path, "r", encoding="utf-8") as f:
            polarity_data = json.load(f)

        print(f"✅ Loaded {len(polarity_data)} feature polarities")
        return polarity_data

    def load_feature_categories(self) -> Dict[str, Any]:
        """
        Load feature categories from JSON configuration.

        Feature categories group related features together (e.g., all features
        related to safety, transportation, etc.). Each category contains:
            - descriptions: Natural language descriptions for semantic matching
            - features: List of actual feature names
            - weight_boost: Optional base weight for the category

        Returns:
            Dict[str, Any]: Raw feature categories data structure

        Example:
            {
                "safety": {
                    "descriptions": ["safe area", "low crime", "security"],
                    "features": ["low crime rate", "safe neighborhood"],
                    "weight_boost": 1.2
                },
                "transport": {
                    "descriptions": ["good transport", "ubahn nearby"],
                    "features": ["ubahn hub", "bus connection"]
                }
            }

        Raises:
            FileNotFoundError: If feature_categories.json doesn't exist
        """

        categories_path = self.config_path / "feature_categories.json"

        with open(categories_path, "r", encoding="utf-8") as f:
            categories_data = json.load(f)

        print(f"✅ Loaded {len(categories_data)} feature categories")
        return categories_data

    def load_district_mappings(self) -> Dict[str, Any]:
        """
        Load district and neighborhood mappings from JSON configuration.

        This configuration defines all Berlin districts and their constituent
        neighborhoods for location-based filtering.

        Returns:
            Dict[str, Any]: Dictionary containing:
                - districts: Mapping of district keys to display names
                - neighborhoods: List of neighborhood names

        Example:
            {
                "districts": {
                    "mitte": "Mitte",
                    "friedrichshain": "Friedrichshain",
                    "prenzlauer_berg": "Prenzlauer Berg"
                },
                "neighborhoods": [
                    "Alexanderplatz",
                    "Boxhagener Platz",
                    "Kollwitzplatz"
                ]
            }

        Raises:
            FileNotFoundError: If district_mappings.json doesn't exist
        """
        district_path = self.config_path / "district_mappings.json"

        with open(district_path, "r", encoding="utf-8") as f:
            district_data = json.load(f)

        # Log loading statistics
        districts_count = len(district_data.get('districts', {}))
        neighborhoods_count = len(district_data.get('neighborhoods', []))

        print(f"✅ Loaded {districts_count} districts and "
              f"{neighborhoods_count} neighborhoods")

        return district_data

    def build_feature_categories(
        self,
        feature_categories_raw: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
        """
        Build embeddings for all feature categories based on their descriptions.

        This method takes the raw category definitions and generates vector
        embeddings for each category by averaging the embeddings of all its
        description texts. These embeddings are used later for semantic matching
        between user queries and feature categories.

        The process:
            1. For each category, take all its description strings
            2. Convert each description to an embedding vector
            3. Average all description embeddings to create a single category embedding
            4. Store both the original category data and the computed embeddings

        Args:
            feature_categories_raw: Raw feature categories data from JSON,
                                   containing descriptions for each category

        Returns:
            Tuple containing:
                - feature_categories: The original, unmodified category data
                - category_embeddings: Dictionary mapping category names to their
                                      averaged embedding vectors

        Example:
            >>> categories_raw = {
            ...     "safety": {
            ...         "descriptions": ["safe area", "low crime"],
            ...         "features": ["low crime rate"]
            ...     }
            ... }
            >>> categories, embeddings = loader.build_feature_categories(categories_raw)
            >>> embeddings["safety"].shape
            (384,)  # Assuming 384-dim embeddings

        Note:
            This is a critical preprocessing step that enables semantic category
            matching. The embeddings are computed once at initialization and
            cached for the lifetime of the application.
        """
        feature_categories = feature_categories_raw
        category_embeddings = {}

        for category, data in feature_categories.items():
            # Generate embeddings for each description text
            desc_embeddings = [
                self.embedder.embed_text(desc) for desc in data['descriptions']
            ]

            # Average all description embeddings to create category embedding
            # This captures the semantic centroid of the category
            category_embeddings[category] = np.mean(desc_embeddings, axis=0)

        print(f"✅ Built embeddings for {len(category_embeddings)} categories")
        return feature_categories, category_embeddings

    # Helper method for validation
    def validate_configs(self) -> bool:
        """
        Validate that all required configuration files exist and are readable.

        This is a utility method that can be called during initialization
        to ensure the system has all necessary configurations.

        Returns:
            bool: True if all configs exist, False otherwise
        """
        required_files = [
            "feature_polarity.json",
            "feature_categories.json",
            "district_mappings.json"
        ]

        for filename in required_files:
            if not (self.config_path / filename).exists():
                print(f"❌ Missing required config: {filename}")
                return False

        print("✅ All configuration files present")
        return True
