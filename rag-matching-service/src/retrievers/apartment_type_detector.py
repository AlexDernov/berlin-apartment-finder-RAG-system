"""
Apartment type detection from natural language queries.
Detects specific apartment types (e.g., penthouse, loft, studio) using a multi-strategy approach.
"""
import re
from typing import Dict, Any, Optional
import numpy as np
from ..embedding_service import EmbeddingService


class ApartmentTypeDetector:
    """
    Detects apartment types from natural language queries using a multi-strategy approach.

    Implements a cascade of matching strategies:
        1. Exact word boundary matching (highest precision)
        2. Keyword substring matching (for longer terms)
        3. Generic query detection (to avoid false positives)
        4. Embedding-based semantic matching (for fuzzy/creative inputs)
        5. Fallback to no filter
    """

    def __init__(self, embedder: EmbeddingService, cosine_similarity_func):
        """
        Initialize the ApartmentTypeDetector.

        Args:
            embedder: EmbeddingService instance for generating embeddings
            cosine_similarity_func: Function to compute cosine similarity
        """
        self.embedder = embedder
        self.cosine_similarity = cosine_similarity_func

        # Apartment type vocabulary organized by specificity
        self.APARTMENT_TYPE_MAPPINGS = {
            # SPECIFIC TYPES (highest priority - exact matches preferred)
            'Penthouse': [
                'penthouse', 'top floor', 'luxury apartment', 'dachgeschoss',
                'penthouse-wohnung', 'luxus apartment', 'luxus-wohnung'
            ],
            'Maisonette': [
                'maisonette', 'duplex', 'two-story apartment',
                'maisonette-wohnung', 'etagenwohnung', 'maisonette apartment'
            ],
            'Loft': [
                'loft', 'open space', 'industrial', 'atelier', 'loftwohnung',
                'loft apartment'
            ],
            'Studio': [
                'studio', 'studio apartment', 'one room', 'efficiency',
                'einzimmerwohnung', '1-zimmer', '1 room', '1-zimmer-wohnung'
            ],
            'WG': [  # WG = Wohngemeinschaft (shared flat)
                'wg', 'shared apartment', 'flatshare', 'wohngemeinschaft',
                'shared', 'roommate', 'mitbewohner', 'wg-zimmer'
            ],
            'Haus': [
                'house', 'haus', 'single family home', 'einfamilienhaus',
                'townhouse', 'reihenhaus', 'villa'
            ],
            # GENERIC TYPES (lowest priority - used as fallback)
            'Wohnung': [
                'flat', 'wohnung', 'apt', 'apartment', '2-zimmer', '3-zimmer',
                'fewo', 'fe-wohnung', 'etagenwohnung'
            ],
        }

        # Terms that indicate a generic apartment query (no specific type)
        self.GENERIC_TYPE_INDICATORS = [
            'apartment', 'flat', 'wohnung', 'room', 'zimmer', 'apt'
        ]

        # Keyword bonuses for embedding matching
        self.KEYWORD_BOOSTS = {
            ('apartment', 'Wohnung'): 0.1,
            ('flat', 'Wohnung'): 0.1,
            ('house', 'Haus'): 0.1,
            ('wg', 'WG'): 0.2,      # Higher boost for WG (very distinctive)
            ('studio', 'Studio'): 0.2,
            ('loft', 'Loft'): 0.2,
            ('penthouse', 'Penthouse'): 0.2,
        }

        # Threshold for embedding matching
        self.EMBEDDING_MATCH_THRESHOLD = 0.75

    def parse_apartment_type(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Dynamically extract apartment type from natural language queries using
        a multi-strategy approach combining exact matching, keyword detection,
        and semantic similarity.

        Args:
            query: Raw user query string (e.g., "2 room penthouse with terrace")

        Returns:
            Optional[Dict[str, Any]]: Dictionary with 'apt_type' key if matched,
                                    None otherwise

        Example:
            >>> detector.parse_apartment_type("loft in kreuzberg")
            ✓✓ EXACT Apartment type matched: Loft -> 'loft'
            {'apt_type': 'Loft'}

            >>> detector.parse_apartment_type("efficiency apartment under 1000")
            ✓ Apartment type keyword found: Studio -> 'efficiency'
            {'apt_type': 'Studio'}

            >>> detector.parse_apartment_type("apartment near park")
            ✓ Generic apartment query - no specific type filter
            None
        """
        query_lower = query.lower()

        # -----------------------------------------------------------------------
        # STRATEGY 1: Exact Word Boundary Matching (Highest Precision)
        # -----------------------------------------------------------------------
        for apt_type, synonyms in self.APARTMENT_TYPE_MAPPINGS.items():
            for synonym in synonyms:
                pattern = r'\b' + re.escape(synonym) + r'\b'
                if re.search(pattern, query_lower):
                    print(
                        f"✓✓ EXACT Apartment type matched: {apt_type} -> '{synonym}'")
                    return {"apt_type": apt_type}

        # -----------------------------------------------------------------------
        # STRATEGY 2: Keyword Substring Matching (Medium Precision)
        # -----------------------------------------------------------------------
        for apt_type, synonyms in self.APARTMENT_TYPE_MAPPINGS.items():
            for synonym in synonyms:
                if len(synonym) > 3 and synonym in query_lower:
                    print(
                        f"✓ Apartment type keyword found: {apt_type} -> '{synonym}'")
                    return {"apt_type": apt_type}

        # -----------------------------------------------------------------------
        # STRATEGY 3: Generic Query Detection
        # -----------------------------------------------------------------------
        has_specific_type = False

        # Check if any specific type (excluding 'Wohnung') appears in query
        for apt_type, synonyms in self.APARTMENT_TYPE_MAPPINGS.items():
            if apt_type == 'Wohnung':  # Skip generic type
                continue
            for synonym in synonyms:
                if synonym in query_lower:
                    has_specific_type = True
                    break
            if has_specific_type:
                break

        # If only generic terms found, don't apply any type filter
        if (any(term in query_lower for term in self.GENERIC_TYPE_INDICATORS)
                and not has_specific_type):
            print(f"✓ Generic apartment query detected - no specific type filter applied")
            return None

        # -----------------------------------------------------------------------
        # STRATEGY 4: Embedding-based Semantic Matching (Lower Precision, Higher Recall)
        # -----------------------------------------------------------------------
        query_embedding = self.embedder.embed_text(query_lower)
        best_match = None
        best_similarity = 0.0

        for apt_type, synonyms in self.APARTMENT_TYPE_MAPPINGS.items():
            # Skip generic type for embedding matching in generic queries
            if apt_type == 'Wohnung' and any(term in query_lower
                                             for term in self.GENERIC_TYPE_INDICATORS):
                continue

            for synonym in synonyms:
                synonym_embedding = self.embedder.embed_text(synonym)
                similarity = self.cosine_similarity(
                    query_embedding, synonym_embedding)

                # Apply keyword boosts for common patterns
                for (keyword, target_type), boost in self.KEYWORD_BOOSTS.items():
                    if keyword in query_lower and apt_type == target_type:
                        similarity += boost

                if similarity > best_similarity and similarity >= self.EMBEDDING_MATCH_THRESHOLD:
                    best_similarity = similarity
                    best_match = apt_type

        if best_match:
            print(f"✓ Apartment type matched via semantic similarity: {best_match} "
                  f"(similarity: {best_similarity:.3f})")
            return {"apt_type": best_match}

        # -----------------------------------------------------------------------
        # STRATEGY 5: Fallback - No Match Found
        # -----------------------------------------------------------------------
        print(f"✓ No apartment type detected in query - skipping type filter")
        return None
