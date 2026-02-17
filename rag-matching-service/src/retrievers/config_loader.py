"""
Configuration loader for ApartmentRetriever.
Handles loading of JSON configuration files and building feature category embeddings.
"""
import json
from pathlib import Path
from typing import Dict, List, Any, Tuple

import numpy as np

from ..embedding_service import EmbeddingService


class ConfigLoader:
    """
    Loads and manages configuration files for the ApartmentRetriever.

    Handles:
        - Feature polarity loading
        - Feature categories loading  
        - District mappings loading
        - Building category embeddings
    """

    def __init__(self, config_path: Path, embedder: EmbeddingService):
        """
        Initialize the ConfigLoader.

        Args:
            config_path: Path to the configuration directory
            embedder: EmbeddingService instance for generating embeddings
        """
        self.config_path = config_path
        self.embedder = embedder

    def load_feature_polarity(self) -> Dict[str, str]:
        """
        Load feature polarity from JSON configuration.

        Returns:
            Dict[str, str]: Mapping of feature names to polarity ("positive"/"negative")
        """
        polarity_path = self.config_path / "feature_polarity.json"
        with open(polarity_path, "r", encoding="utf-8") as f:
            polarity_data = json.load(f)

        print(f"✅ Loaded {len(polarity_data)} feature polarities")
        return polarity_data

    def load_feature_categories(self) -> Dict[str, Any]:
        """
        Load feature categories from JSON configuration.

        Returns:
            Dict[str, Any]: Raw feature categories data
        """
        categories_path = self.config_path / "feature_categories.json"
        with open(categories_path, "r", encoding="utf-8") as f:
            categories_data = json.load(f)

        print(f"✅ Loaded {len(categories_data)} feature categories")
        return categories_data

    def load_district_mappings(self) -> Dict[str, Any]:
        """
        Load district and neighborhood mappings from JSON configuration.

        Returns:
            Dict[str, Any]: Dictionary containing districts and neighborhoods
        """
        district_path = self.config_path / "district_mappings.json"
        with open(district_path, "r", encoding="utf-8") as f:
            district_data = json.load(f)

        print(f"✅ Loaded {len(district_data.get('districts', {}))} districts and "
              f"{len(district_data.get('neighborhoods', []))} neighborhoods")
        return district_data

    def build_feature_categories(
        self,
        feature_categories_raw: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Dict[str, np.ndarray]]:
        """
        Build embeddings for all feature categories based on their descriptions.
        These embeddings are used for semantic feature matching later.

        Args:
            feature_categories_raw: Raw feature categories data from JSON

        Returns:
            Tuple containing:
                - feature_categories: Processed feature categories
                - category_embeddings: Embeddings for each category
        """
        feature_categories = feature_categories_raw
        category_embeddings = {}

        for category, data in feature_categories.items():
            desc_embeddings = [
                self.embedder.embed_text(desc) for desc in data['descriptions']
            ]
            category_embeddings[category] = np.mean(desc_embeddings, axis=0)

        print(f"✅ Built embeddings for {len(category_embeddings)} categories")
        return feature_categories, category_embeddings
