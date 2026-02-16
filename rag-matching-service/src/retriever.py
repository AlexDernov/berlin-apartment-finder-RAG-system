import re
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
from elasticsearch import Elasticsearch

from src.embedding_service import EmbeddingService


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
        BASE_DIR = Path(__file__).resolve().parent.parent
        self.config_path = BASE_DIR / config_path

        # Load JSON configuration files
        self._load_configs()
        # Build feature category embeddings for semantic matching
        self._build_feature_categories()

        # Pre-compute query intent detection using feature embeddings
        self._detect_query_intent(self.feature_to_embedding)

        print(
            f"✅ Configs loaded: {len(self.FEATURE_POLARITY)} polarities, "
            f"{len(self.feature_categories_raw)} categories, "
            f"{len(self.berlin_districts)} districts, "
            f"{len(self.berlin_neighborhoods)} neighborhoods"
        )
    # -------------------------------------------------------------------------
    # CONFIG & FEATURE LOADING
    # -------------------------------------------------------------------------

    def _load_configs(self) -> None:
        """
        Load all configuration files:
        - Feature polarity
        - Feature categories
        - District & neighborhood mappings
        """
        # Feature Polarity
        polarity_path = self.config_path / "feature_polarity.json"
        with open(polarity_path, "r", encoding="utf-8") as f:
            self.FEATURE_POLARITY = json.load(f)

        # Feature Categories
        categories_path = self.config_path / "feature_categories.json"
        with open(categories_path, "r", encoding="utf-8") as f:
            self.feature_categories_raw = json.load(f)

        # District Mappings
        district_path = self.config_path / "district_mappings.json"
        with open(district_path, "r", encoding="utf-8") as f:
            district_data = json.load(f)
            self.berlin_districts = district_data["districts"]
            self.berlin_neighborhoods = district_data["neighborhoods"]

        print(f"✅ Configs geladen: {len(self.FEATURE_POLARITY)} Polaritäten, "
              f"{len(self.feature_categories_raw)} Kategorien, "
              f"{len(self.berlin_districts)} Districts, "
              f"{len(self.berlin_neighborhoods)} Neighborhoods")

    def _build_feature_categories(self) -> None:
        """
        Build embeddings for all feature categories based on their descriptions.
        These embeddings are used for semantic feature matching later.
        """
        self.feature_categories = self.feature_categories_raw
        self.category_embeddings = {}

        for category, data in self.feature_categories.items():
            desc_embeddings = [
                self.embedder.embed_text(desc) for desc in data['descriptions']
            ]
            self.category_embeddings[category] = np.mean(desc_embeddings,
                                                         axis=0)

    # -------------------------------------------------------------------------
    # UTILITY METHODS
    # -------------------------------------------------------------------------

    def cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity between two vectors."""
        a = np.array(a)
        b = np.array(b)

        # Handle zero vectors gracefully
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)

        if norm_a == 0 or norm_b == 0:
            return 0.0

        return float(np.dot(a, b) / (norm_a * norm_b))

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
            4. Determine retrieval intent (structured / semantic / hybrid)
            5. Build Elasticsearch query (including KNN for embeddings)
            6. Execute search and format results
        """
        # 1️⃣ Generate embedding
        query_embedding = self.embedder.embed_text(query)

        # 2️⃣ Parse query into structured filters
        parsed_filters = self._parse_query_for_filters(query)

        # 3️⃣ Merge external filters
        if filters:
            for key, value in filters.items():
                if value is not None:
                    parsed_filters[key] = value

        # 4️⃣ Determine query intent
        intent = self._detect_query_intent(parsed_filters)

        # 5️⃣ Build Elasticsearch query
        search_body = self._build_search_query(
            query_embedding=query_embedding, filters=parsed_filters, k=k, intent=intent
        )

        # 6️⃣ Execute search
        response = self.es.search(index=self.index_name, **search_body)

        # 7️⃣ Post-process and return top k results
        return self._format_results(response, k)

    # -------------------------------------------------------------------------
    # QUERY PARSING
    # -------------------------------------------------------------------------

    def _parse_query_for_filters(self, query: str) -> Dict[str, Any]:
        """
        Extract structured filters and semantic features from a user query.

        Handles:
            - District / neighborhood recognition
            - Rooms, price, size
            - Apartment type
            - First tenant
            - Semantic district feature matching
        """
        filters: Dict[str, Any] = {}
        ql = query.lower()

        # -------------------------
        # 1️⃣ LOCATION DETECTION
        # -------------------------
        neighborhood_matches = []
        district_matches = []

        # Detect neighborhoods
        for neighborhood in self.berlin_neighborhoods:
            pattern = r'\b' + re.escape(neighborhood) + r'\b'
            if re.search(pattern, ql):
                neighborhood_matches.append(neighborhood.title())
                print(f"✓ Exact neighborhood match: {neighborhood}")

        # Detect districts only if no neighborhood matched
        if not neighborhood_matches:
            for district_key, district_value in self.berlin_districts.items():
                pattern = r'\b' + re.escape(district_key) + r'\b'
                if re.search(pattern, ql):
                    district_matches.append(district_value)
                    print(f"✓ District matches: {district_matches}")

        # Build location filters
        if neighborhood_matches:
            primary = neighborhood_matches[0]
            filters["location_query"] = {
                "bool": {
                    "should": [
                        {"match_phrase": {"neighborhood": {
                            "query": primary, "boost": 5.0, "slop": 1}}},
                        {"term": {"neighborhood.keyword": {
                            "value": primary.title(), "boost": 4.0}}},
                        {"match": {"neighborhood": {"query": primary,
                                                    "boost": 3.0, "operator": "and"}}},
                    ],
                    "minimum_should_match": 1
                }
            }
        elif district_matches:
            primary = district_matches[0]
            filters["location_query"] = {
                "bool": {
                    "should": [
                        {"match_phrase": {"district": {
                            "query": primary, "boost": 5.0, "slop": 1}}},
                        {"term": {"district.keyword": {
                            "value": primary.title(), "boost": 4.0}}},
                        {"match": {"district": {"query": primary,
                                                "boost": 3.0, "operator": "and"}}},
                    ],
                    "minimum_should_match": 1
                }
            }

        # -------------------------
        # 2️⃣ ROOMS / PRICE / SIZE
        # -------------------------
        # Rooms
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

        # Price
        price_patterns = [
            r"under\s*\$?€?\s*(\d+)",
            r"up\s+to\s+\$?€?\s*(\d+)",
            r"max\s+\$?€?\s*(\d+)",
            r"bis\s+(\d+)",
            r"unter\s+(\d+)",
            r"<\s*(\d+)",
            r"under\s*(\d+)",
            r"max\.?\s*(\d+)",
            r"budget\s*(\d+)",
            r"(\d+)\s*euro",
            r"(\d+)\s*€",
            r"price under (\d+)",
            r"preis bis (\d+)",
        ]
        for pattern in price_patterns:
            if m := re.search(pattern, ql):
                filters["price__lte"] = float(m.group(1))
                break

        # Size
        if m := re.search(r"at\s+least\s+(\d+)\s*sqm", ql):
            filters["size__gte"] = float(m.group(1))
            print(f"✓ Size filter: >= {filters['size__gte']}")
        if m := re.search(r"up\s+to\s+(\d+)\s*sqm", ql):
            filters["size__lte"] = float(m.group(1))
            print(f"✓ Size filter: <= {filters['size__lte']}")
        if m := re.search(r"(\d+)\s*\+\s*sqm", ql):
            filters["size__gte"] = float(m.group(1))
            print(f"✓ Size filter: >= {filters['size__gte']}")
        if m := re.search(r"(\d+)\s*-\s*(\d+)\s*sqm", ql):
            filters["size__gte"] = float(m.group(1))
            filters["size__lte"] = float(m.group(2))
            print(
                f"✓ Size filter: {filters['size__gte']}-{filters['size__lte']} sqm"
            )

        # -------------------------
        # 3️⃣ APARTMENT TYPE DETECTION
        # -------------------------

        apt_type_result = self._parse_apartment_type(query)
        if apt_type_result:
            filters.update(apt_type_result)
            print(f"✓ Apartment type: {apt_type_result['apt_type']}")

        # -------------------------
        # 4️⃣ FIRST TENANT
        # -------------------------
        first_tenant_patterns = [
            "first tenant",
            "erstmieter",
            "erstbezug",
            "first occupancy",
            "new building",
            "neubau",
            "erstvermietung",
        ]
        for pattern in first_tenant_patterns:
            if pattern in ql:
                filters["first_tenant"] = "yes"
                print(f"✓ First tenant filter")
                break

        # -------------------------
        # 5️⃣ SEMANTIC DISTRICT FEATURES
        # -------------------------
        self._match_district_features_semantic(ql, filters)

        return filters

    # -------------------------------------------------------------------------
    # SEMANTIC FEATURE MATCHING
    # -------------------------------------------------------------------------

    def _is_feature_relevant_query(self, query: str) -> tuple:
        """
        Dynamically detect if a query is feature-related using semantic understanding.

        This method determines whether a user query should trigger feature-based
        matching or if it's purely about structural filters (price, rooms, etc.).
        The approach combines heuristic rules with semantic similarity to avoid
        hard-coded keyword lists while maintaining high accuracy.

        Args:
            query: The raw user query string

        Returns:
            tuple: (is_relevant: bool, confidence_score: float)
                - is_relevant: True if query appears to request specific features
                - confidence_score: Similarity score to best matching category (0.0-1.0)

        Example:
            >>> retriever._is_feature_relevant_query("quiet apartment near park")
            ✓ Feature-relevant query (best: elderly_friendly, sim: 0.612)
            (True, 0.612)

            >>> retriever._is_feature_relevant_query("2 room apartment under 1500")
            ✓ Query contains only filter keywords - NO feature matching
            (False, 0.0)
        """
        query_lower = query.lower()

        # -----------------------------------------------------------------------
        # 1️⃣ HEURISTIC EXCLUSION: Filter-only queries
        # -----------------------------------------------------------------------
        # Queries consisting only of apartment types and numeric constraints
        # should not trigger feature matching (e.g., "3 room apartment", "studio under 800")
        words = query_lower.split()

        # Short queries (≤3 words) are likely pure structural filters
        if len(words) <= 3:
            # Extract non-numeric words (removing digits like "2", "3", "800")
            non_number_words = [
                w for w in words if not any(c.isdigit() for c in w)
            ]

            # Known filter-only vocabulary - these words alone don't indicate feature interest
            filter_only_vocabulary = {
                # Apartment types
                'room', 'rooms', 'bedroom', 'zimmer', 'apartment', 'flat',
                'wohnung', 'studio', 'loft', 'haus', 'house', 'wg',
                'efficiency', 'maisonette', 'penthouse', 'bungalow',
                # Price/numeric qualifiers
                'under', 'bis', 'max', 'unter', 'eur', 'euro',
                # Size indicators
                'sqm', 'qm'
            }

            # If all non-numeric words are filter-only, this is NOT a feature query
            if all(w in filter_only_vocabulary for w in non_number_words):
                print(f"✓ Query contains only filter keywords - NO feature matching")
                return False, 0.0

        # -----------------------------------------------------------------------
        # 2️⃣ EXPLICIT INTENT DETECTION: High-confidence feature indicators
        # -----------------------------------------------------------------------
        # These keywords strongly suggest the user is describing desired features
        explicit_intent_indicators = [
            # English indicators
            'with', 'without', 'near', 'close to', 'has', 'have', 'want', 'need',
            'looking for', 'prefer', 'good', 'bad', 'quiet', 'loud', 'safe',
            # German indicators
            'mit', 'ohne', 'nahe', 'brauche', 'suche', 'möchte',
            # Sentiment/quality indicators
            'avoid', 'great', 'excellent', 'poor', 'lack'
        ]

        has_explicit_indicator = any(
            indicator in query_lower for indicator in explicit_intent_indicators
        )

        if has_explicit_indicator:
            print(f"✓ Explicit feature intent detected - activating feature matching")
            return True, 1.0  # Maximum confidence for explicit indicators

        # -----------------------------------------------------------------------
        # 3️⃣ SEMANTIC ANALYSIS: Compare query against feature categories
        # -----------------------------------------------------------------------
        # Even without explicit keywords, the query might semantically relate to features
        # e.g., "place for elderly person" → elderly_friendly category
        query_embedding = self.embedder.embed_text(query)

        max_category_similarity = 0.0
        best_matching_category = None

        # Find the best matching feature category
        for category, category_embedding in self.category_embeddings.items():
            similarity = self.cosine_similarity(
                query_embedding, category_embedding)
            if similarity > max_category_similarity:
                max_category_similarity = similarity
                best_matching_category = category

        # -----------------------------------------------------------------------
        # 4️⃣ THRESHOLD-BASED DECISION
        # -----------------------------------------------------------------------
        # If the query semantically aligns with ANY feature category above threshold,
        # treat it as a feature-relevant query
        FEATURE_RELEVANCE_THRESHOLD = 0.35  # Empirically determined threshold

        is_feature_relevant = max_category_similarity >= FEATURE_RELEVANCE_THRESHOLD

        if is_feature_relevant:
            print(f"✓ Feature-relevant query detected (best category: '{best_matching_category}', "
                  f"similarity: {max_category_similarity:.3f})")
        else:
            print(
                f"✓ Non-feature query (max category similarity: {max_category_similarity:.3f})")

        return is_feature_relevant, max_category_similarity

    def _match_district_features_semantic(
        self,
        query: str,
        filters: Dict[str, Any],
        category_threshold: float = 0.40,
        max_categories: int = 2,
        max_features_per_category: int = 2,
    ) -> None:
        """
        Perform dynamic semantic matching of district-level features from natural language queries.

        This method analyzes user queries to extract relevant district features by:
        1. Breaking the query into meaningful phrases
        2. Matching phrases against pre-defined feature categories using embeddings
        3. Aggregating category scores across phrases
        4. Selecting top categories based on similarity thresholds
        5. Extracting positive and negative features
        6. Applying smart rules for feature incompatibilities

        The extracted features are stored in the filters dictionary for later use in
        Elasticsearch queries (high/medium boost for positives, must_not for negatives).

        Args:
            query: Raw user query string (e.g., "quiet apartment near park with good transport")
            filters: Filter dictionary to populate with extracted features
            category_threshold: Minimum similarity score for category selection (default: 0.40)
            max_categories: Maximum number of categories to consider (default: 2)
            max_features_per_category: Maximum features to extract per category (default: 2)

        Returns:
            None - results are stored in the filters dictionary with keys:
                - district_features_high_boost: Top positive features (boost=5.0)
                - district_features_medium_boost: Secondary positive features (boost=2.0)
                - district_features_negative: Features to exclude (must_not)

        Example:
            >>> filters = {}
            >>> retriever._match_district_features_semantic(
            ...     "safe area for children with good schools",
            ...     filters
            ... )
            >>> print(filters.get("district_features_high_boost"))
            ['low crime rate', 'strong pediatric care']
            >>> print(filters.get("district_features_negative"))
            ['active nightlife', 'many evening venues']
        """

        # -----------------------------------------------------------------------
        # EARLY EXIT CONDITIONS
        # -----------------------------------------------------------------------

        # Exit if no feature embeddings are available
        if not self.feature_to_embedding:
            print("⚠️ No feature embeddings available")
            return

        # Exit if query is not feature-relevant (e.g., pure filter query)
        is_relevant, _ = self._is_feature_relevant_query(query)
        if not is_relevant:
            print("⚠️ Query not feature-relevant")
            return

        # -----------------------------------------------------------------------
        # QUERY INTENT DETECTION
        # -----------------------------------------------------------------------
        query_lower = query.lower()
        query_emb = self.embedder.embed_text(query)

        # Detect positive intent indicators (user wants specific features)
        POSITIVE_INTENT_KEYWORDS = [
            "with", "has", "good", "great", "excellent", "and", "und", "near",
            "close to", "nahe", "nearby", "nice", "want", "need", "mit"
        ]
        user_wants_positive = any(
            keyword in query_lower for keyword in POSITIVE_INTENT_KEYWORDS
        )

        # Detect negative intent indicators (user wants to avoid features)
        NEGATIVE_INTENT_KEYWORDS = [
            "without", "no", "not", "avoid", "bad", "poor", "lack", "ohne",
            "kein", "nicht"
        ]
        user_wants_negative = any(
            keyword in query_lower for keyword in NEGATIVE_INTENT_KEYWORDS
        )

        # Detect explicit nightlife interest (to avoid false positive blocking)
        NIGHTLIFE_KEYWORDS = [
            "nightlife", "nachtleben", "bars", "clubs", "party", "ausgehen",
            "evening", "late", "venues", "abend"
        ]
        user_wants_nightlife = any(
            keyword in query_lower for keyword in NIGHTLIFE_KEYWORDS
        )

        # =========================================================================
        # STEP 1: QUERY PHRASE EXTRACTION
        # =========================================================================
        """
        Split the query into meaningful phrases using common separators.
        Remove filter words (apartment types, prepositions, etc.) and numbers
        to focus on feature-relevant content.
        """
        phrases = []
        # Split on commas, 'and', 'und', 'with', 'mit'
        separators = r'[,]|\s+und\s+|\s+and\s+|\s+with\s+|\s+mit\s+'
        raw_phrases = re.split(separators, query_lower)

        # Words to filter out (structural elements, not feature-related)
        FILTER_WORDS = {
            # Apartment types
            'zimmer', 'room', 'bedroom', 'apartment', 'wohnung', 'flat',
            'studio', 'loft', 'haus', 'house', 'maisonette', 'penthouse', 'bungalow',
            # Price indicators
            'bis', 'under', 'eur', 'euro',
            # Sentiment words (handled separately)
            'good', 'guter', 'gute', 'great',
            # Pronouns and articles
            'i', 'want', 'need', 'looking', 'for', 'ich', 'brauche', 'suche',
            'a', 'an', 'the', 'der', 'die', 'das', 'ein', 'eine',
            'my', 'mein', 'meine', 'our', 'unser',
        }

        for raw_phrase in raw_phrases:
            phrase = raw_phrase.strip()

            # Filter out non-feature words and numbers
            phrase_words = []
            for word in phrase.split():
                if (word not in FILTER_WORDS and
                    not word.isdigit() and
                        len(word) >= 2):
                    phrase_words.append(word)

            # Reconstruct cleaned phrase if any words remain
            if phrase_words:
                cleaned_phrase = ' '.join(phrase_words)
                if len(cleaned_phrase) >= 2:
                    phrases.append(cleaned_phrase)

        print(f"\n🔍 Extracted meaningful phrases: {phrases}")

        # Fallback: If no phrases remain, use the cleaned full query
        if not phrases:
            cleaned_full = ' '.join([
                word for word in query_lower.split()
                if word not in FILTER_WORDS and not word.isdigit() and len(word) > 2
            ])

            if cleaned_full and len(cleaned_full) > 3:
                phrases = [cleaned_full]
                print(f"   → Fallback to cleaned full query: '{cleaned_full}'")
            else:
                print("   → No valid phrases to analyze - exiting")
                return

        # =========================================================================
        # STEP 2: PHRASE-LEVEL CATEGORY RANKING
        # =========================================================================
        """
        For each extracted phrase, compute similarity scores against all feature
        categories using embedding cosine similarity.
        """

        phrase_category_scores = {}

        for phrase in phrases:
            phrase_embedding = self.embedder.embed_text(phrase)
            phrase_scores = []

            for category, category_embedding in self.category_embeddings.items():
                similarity = self.cosine_similarity(
                    phrase_embedding, category_embedding)
                phrase_scores.append((category, similarity))

            # Sort by similarity (highest first)
            phrase_scores.sort(key=lambda x: x[1], reverse=True)
            phrase_category_scores[phrase] = phrase_scores

            # Debug output
            print(f"\nPhrase: '{phrase}'")
            print(f"  Top 3 matching categories:")
            for category, similarity in phrase_scores[:3]:
                print(f"    - {category}: {similarity:.3f}")

        # =========================================================================
        # STEP 3: AGGREGATE CATEGORY SCORES ACROSS PHRASES
        # =========================================================================
        """
        Combine scores from all phrases to get overall category relevance.
        Uses maximum score per category (best match from any phrase).
        """

        aggregated_category_scores = {}

        for phrase, scores in phrase_category_scores.items():
            # Consider only top 3 categories per phrase
            for category, similarity in scores[:3]:
                if category not in aggregated_category_scores:
                    aggregated_category_scores[category] = []
                aggregated_category_scores[category].append(similarity)

        # Take maximum score per category (strongest phrase-category match)
        final_category_scores = {}
        for category, scores in aggregated_category_scores.items():
            final_category_scores[category] = max(scores)

        # Sort categories by final score
        category_rankings = sorted(
            final_category_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )

        print("\n--- FINAL CATEGORY RANKING (aggregated across phrases) ---")
        for category, similarity in category_rankings[:10]:
            print(f"{category:25} similarity: {similarity:.3f}")

        # =========================================================================
        # STEP 4: SELECT TOP CATEGORIES
        # =========================================================================
        """
        Select categories that meet the similarity threshold, adjusting threshold
        based on detected intent (negative intent → lower threshold).
        """

        selected_categories = []
        effective_threshold = category_threshold

        # Adjust threshold based on intent
        if user_wants_negative:
            effective_threshold = max(0.35, category_threshold - 0.10)
            print(
                f"   ⚠️  Negative intent detected → threshold reduced to {effective_threshold:.3f}")
        elif user_wants_positive:
            effective_threshold = max(0.35, category_threshold - 0.05)
            print(
                f"   ✓ Positive intent detected → using threshold: {effective_threshold:.3f}")

        # Select top categories above threshold
        for category, similarity in category_rankings:
            if similarity >= effective_threshold and len(selected_categories) < max_categories:
                features = self.feature_categories[category]['features']
                selected_categories.append((category, similarity, features))

        if not selected_categories:
            print(f"✓ No categories above threshold {category_threshold:.3f}")
            return

        print(f"\n✅ SELECTED CATEGORIES (Top {len(selected_categories)}):")
        for category, similarity, _ in selected_categories:
            print(f"  - {category}: {similarity:.3f}")

        # =========================================================================
        # STEP 5: EXTRACT FEATURES FROM SELECTED CATEGORIES
        # =========================================================================
        """
        Collect all features from selected categories and add direct high-similarity
        feature matches.
        """

        feature_scores = {}

        # Add features from selected categories (using category similarity)
        for category, category_similarity, features in selected_categories:
            for feature in features[:max_features_per_category]:
                feature_scores[feature] = category_similarity

        # Add direct feature matches (high similarity to query)
        for feature, feature_embedding in self.feature_to_embedding.items():
            direct_similarity = self.cosine_similarity(
                query_emb, feature_embedding)

            if direct_similarity >= 0.5:  # Threshold for direct matches
                feature_scores[feature] = max(
                    feature_scores.get(feature, 0),
                    direct_similarity
                )
                print(
                    f"  ⭐ Direct feature match: {feature} (similarity: {direct_similarity:.3f})")

        if not feature_scores:
            print("✓ No features extracted from selected categories")
            return

        # =========================================================================
        # STEP 6: CLASSIFY FEATURES AS POSITIVE OR NEGATIVE
        # =========================================================================
        """
        Sort features by score and classify based on polarity and intent.
        """

        sorted_features = sorted(
            feature_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )

        all_positive_features = []
        negative_features = []

        if user_wants_negative:
            # Negative intent: block all matched features
            print("🔴 NEGATIVE INTENT DETECTED - blocking all matched features")
            for feature, score in sorted_features:
                negative_features.append(feature)
        else:
            # Normal/positive intent: separate by polarity
            for feature, score in sorted_features:
                polarity = self.FEATURE_POLARITY.get(feature, "positive")

                if polarity == "negative":
                    negative_features.append(feature)
                else:
                    all_positive_features.append((feature, score))

        # =========================================================================
        # STEP 7: AUTO-BLOCK NEGATIVES FROM SAME CATEGORIES
        # =========================================================================
        """
        Automatically block all negative features that belong to the same categories
        as selected positive features.
        """

        if all_positive_features and selected_categories:
            # Get categories of selected positive features
            positive_categories = {
                category for category, _, _ in selected_categories}

            print(
                f"🛡️  Auto-blocking negative features from categories: {positive_categories}")

            # Scan all features in these categories for negatives
            for category in positive_categories:
                category_features = self.feature_categories[category]['features']

                for feature in category_features:
                    polarity = self.FEATURE_POLARITY.get(feature, "positive")

                    if polarity == "negative" and feature not in negative_features:
                        negative_features.append(feature)
                        print(f"   ⛔ Auto-blocked from {category}: {feature}")
            # =====================================================================
            # STEP 8: APPLY SMART INCOMPATIBILITY RULES
            # =====================================================================
            """
            Apply confidence-based smart rules for feature incompatibilities
            (e.g., blocking nightlife for safety/family contexts).
            """
            self._apply_smart_rules(
                selected_categories_with_scores=[
                    (category, similarity) for category, similarity, _ in selected_categories
                ],
                filters=filters,
                query=query,
                negative_features=negative_features,
                user_wants_nightlife=user_wants_nightlife
            )

        # =========================================================================
        # STEP 9: POPULATE FILTERS FOR ELASTICSEARCH
        # =========================================================================
        """
        Store extracted features in the filters dictionary for query construction.
        """

        if all_positive_features:
            # Top 3 features get high boost (5.0)
            filters["district_features_high_boost"] = [
                feature for feature, _ in all_positive_features[:3]
            ]

            # Next 3 features get medium boost (2.0)
            if len(all_positive_features) > 3:
                filters["district_features_medium_boost"] = [
                    feature for feature, _ in all_positive_features[3:6]
                ]

            print(
                f"🔴 HIGH BOOST features: {filters['district_features_high_boost']}")
            print(
                f"🟡 MEDIUM BOOST features: {filters.get('district_features_medium_boost', [])}")

        if negative_features:
            # Limit to top 5 negative features to avoid over-blocking
            filters["district_features_negative"] = negative_features[:5]
            print(
                f"🔵 NEGATIVE (blocked) features: {filters['district_features_negative']}")

    # -----------------------------------------------------------------------------
    # SMART RULES FOR FEATURE INCOMPATIBILITIES
    # -----------------------------------------------------------------------------

    def _apply_smart_rules(
        self,
        selected_categories_with_scores: List[tuple],
        filters: Dict[str, Any],
        query: str,
        negative_features: List[str],
        user_wants_nightlife: bool
    ) -> None:
        """
        Apply intelligent blocking rules based on category confidence and context.

        These rules prevent incompatible feature combinations by automatically
        blocking features that conflict with the user's apparent intent.
        Rules are applied only when confidence is high to avoid false positives.

        Args:
            selected_categories_with_scores: List of (category, similarity_score) tuples
            filters: Filter dictionary to update with negative features
            query: Original user query (for context detection)
            negative_features: Current list of negative features (will be extended)
            user_wants_nightlife: Whether user explicitly asked for nightlife

        Example:
            If user searches for "safe area for children" with high safety confidence,
            nightlife features are automatically blocked.
        """

        # -------------------------------------------------------------------------
        # CONSTANTS
        # -------------------------------------------------------------------------

        # Confidence thresholds for automatic blocking
        SAFETY_HIGH_CONFIDENCE = 0.6      # Safety category threshold
        FAMILY_HIGH_CONFIDENCE = 0.55     # Family-friendly category threshold
        ELDERLY_HIGH_CONFIDENCE = 0.6     # Elderly-friendly category threshold

        # Nightlife features to block when incompatible contexts are detected
        NIGHTLIFE_FEATURES = [
            'active nightlife',
            'many evening venues',
            'many late venues',
            'dining and drinks hub',
            'good venue selection'
        ]

        # Context keywords for sensitive user groups
        ELDERLY_KEYWORDS = ['ältere', 'senior',
                            'old', 'elderly', 'rentner', 'pensionär']
        FAMILY_KEYWORDS = ['kind', 'familie',
                           'family', 'children', 'kid', 'child']
        SAFETY_KEYWORDS = ['safe', 'sicher', 'security', 'crime']

        # -------------------------------------------------------------------------
        # CONTEXT DETECTION
        # -------------------------------------------------------------------------
        query_lower = query.lower()

        has_elderly_context = any(
            keyword in query_lower for keyword in ELDERLY_KEYWORDS)
        has_family_context = any(
            keyword in query_lower for keyword in FAMILY_KEYWORDS)
        has_safety_context = any(
            keyword in query_lower for keyword in SAFETY_KEYWORDS)

        print(f"\n🛡️  SMART RULE EVALUATION:")
        if has_elderly_context or has_family_context or has_safety_context:
            print(f"   Context detected: "
                  f"{'elderly ' if has_elderly_context else ''}"
                  f"{'family ' if has_family_context else ''}"
                  f"{'safety ' if has_safety_context else ''}")

        # -------------------------------------------------------------------------
        # RULE APPLICATION
        # -------------------------------------------------------------------------

        for category, score in selected_categories_with_scores:

            # RULE 1: Safety context → block nightlife
            if category == 'safety':
                if score >= SAFETY_HIGH_CONFIDENCE or has_safety_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(safety confidence: {score:.3f}"
                          f"{' + explicit context' if has_safety_context else ''})")

                    # Ensure negative features list exists
                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    # Add all nightlife features to block list
                    for feature in NIGHTLIFE_FEATURES:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)
                            print(f"      ⛔ Blocked: {feature}")

            # RULE 2: Family-friendly context → block nightlife
            elif category == 'family_friendly':
                if score >= FAMILY_HIGH_CONFIDENCE or has_family_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(family confidence: {score:.3f}"
                          f"{' + explicit context' if has_family_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in NIGHTLIFE_FEATURES:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)
                            print(f"      ⛔ Blocked: {feature}")

            # RULE 3: Elderly-friendly context → block nightlife
            elif category == 'elderly_friendly':
                if score >= ELDERLY_HIGH_CONFIDENCE or has_elderly_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(elderly confidence: {score:.3f}"
                          f"{' + explicit context' if has_elderly_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in NIGHTLIFE_FEATURES:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)
                            print(f"      ⛔ Blocked: {feature}")

        # -------------------------------------------------------------------------
        # SUMMARY
        # -------------------------------------------------------------------------
        if filters.get('district_features_negative'):
            print(f"\n   📊 SMART RULES RESULT: {len(filters['district_features_negative'])} "
                  f"negative features total")

    def _parse_apartment_type(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Dynamically extract apartment type from natural language queries using
        a multi-strategy approach combining exact matching, keyword detection,
        and semantic similarity.

        The method implements a cascade of matching strategies with decreasing
        priority to balance precision and recall:
        1. Exact word boundary matching (highest precision)
        2. Keyword substring matching (for longer terms)
        3. Generic query detection (to avoid false positives)
        4. Embedding-based semantic matching (for fuzzy/creative inputs)
        5. Fallback to no filter

        Args:
            query: Raw user query string (e.g., "2 room penthouse with terrace")

        Returns:
            Optional[Dict[str, Any]]: Dictionary with 'apt_type' key if matched,
                                    None otherwise

        Example:
            >>> retriever._parse_apartment_type("loft in kreuzberg")
            ✓✓ EXACT Apartment type matched: Loft -> 'loft'
            {'apt_type': 'Loft'}

            >>> retriever._parse_apartment_type("efficiency apartment under 1000")
            ✓ Apartment type keyword found: Studio -> 'efficiency'
            {'apt_type': 'Studio'}

            >>> retriever._parse_apartment_type("apartment near park")
            ✓ Generic apartment query - no specific type filter
            None
        """
        query_lower = query.lower()

        # -----------------------------------------------------------------------
        # APARTMENT TYPE VOCABULARY
        # -----------------------------------------------------------------------
        # Organized by specificity - specific types get higher priority,
        # generic types ('Wohnung') act as catch-all with lower priority
        APARTMENT_TYPE_MAPPINGS = {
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
        GENERIC_TYPE_INDICATORS = [
            'apartment', 'flat', 'wohnung', 'room', 'zimmer', 'apt'
        ]

        # -----------------------------------------------------------------------
        # STRATEGY 1: Exact Word Boundary Matching (Highest Precision)
        # -----------------------------------------------------------------------
        # Uses regex word boundaries to ensure exact matches only
        # e.g., "loft" matches but "loft apartment" still matches via word boundary
        for apt_type, synonyms in APARTMENT_TYPE_MAPPINGS.items():
            for synonym in synonyms:
                # \b ensures word boundary matching (prevents partial matches)
                pattern = r'\b' + re.escape(synonym) + r'\b'
                if re.search(pattern, query_lower):
                    print(
                        f"✓✓ EXACT Apartment type matched: {apt_type} -> '{synonym}'")
                    return {"apt_type": apt_type}

        # -----------------------------------------------------------------------
        # STRATEGY 2: Keyword Substring Matching (Medium Precision)
        # -----------------------------------------------------------------------
        # For longer synonyms (>3 chars), substring matching is acceptable
        # e.g., "penthouse" in "luxury penthouse with view"
        for apt_type, synonyms in APARTMENT_TYPE_MAPPINGS.items():
            for synonym in synonyms:
                if len(synonym) > 3 and synonym in query_lower:
                    print(
                        f"✓ Apartment type keyword found: {apt_type} -> '{synonym}'")
                    return {"apt_type": apt_type}

        # -----------------------------------------------------------------------
        # STRATEGY 3: Generic Query Detection
        # -----------------------------------------------------------------------
        # If query contains only generic terms without specific types,
        # return None to avoid false positives
        has_specific_type = False

        # Check if any specific type (excluding 'Wohnung') appears in query
        for apt_type, synonyms in APARTMENT_TYPE_MAPPINGS.items():
            if apt_type == 'Wohnung':  # Skip generic type
                continue
            for synonym in synonyms:
                if synonym in query_lower:
                    has_specific_type = True
                    break
            if has_specific_type:
                break

        # If only generic terms found, don't apply any type filter
        if (any(term in query_lower for term in GENERIC_TYPE_INDICATORS)
                and not has_specific_type):
            print(f"✓ Generic apartment query detected - no specific type filter applied")
            return None

        # -----------------------------------------------------------------------
        # STRATEGY 4: Embedding-based Semantic Matching (Lower Precision, Higher Recall)
        # -----------------------------------------------------------------------
        # Uses sentence embeddings to match creative/indirect descriptions
        # e.g., "place with open floor plan" → Loft

        # High threshold to maintain precision with semantic matching
        EMBEDDING_MATCH_THRESHOLD = 0.75
        # Keyword bonuses to boost common patterns
        KEYWORD_BOOSTS = {
            ('apartment', 'Wohnung'): 0.1,
            ('flat', 'Wohnung'): 0.1,
            ('house', 'Haus'): 0.1,
            ('wg', 'WG'): 0.2,      # Higher boost for WG (very distinctive)
            ('studio', 'Studio'): 0.2,
            ('loft', 'Loft'): 0.2,
            ('penthouse', 'Penthouse'): 0.2,
        }

        query_embedding = self.embedder.embed_text(query_lower)
        best_match = None
        best_similarity = 0.0

        for apt_type, synonyms in APARTMENT_TYPE_MAPPINGS.items():
            # Skip generic type for embedding matching in generic queries
            if apt_type == 'Wohnung' and any(term in query_lower
                                             for term in GENERIC_TYPE_INDICATORS):
                continue

            for synonym in synonyms:
                synonym_embedding = self.embedder.embed_text(synonym)
                similarity = self.cosine_similarity(
                    query_embedding, synonym_embedding)

                # Apply keyword boosts for common patterns
                for (keyword, target_type), boost in KEYWORD_BOOSTS.items():
                    if keyword in query_lower and apt_type == target_type:
                        similarity += boost
                        # Debug output for transparency
                        # print(f"   Boost applied: +{boost} for '{keyword}' → {target_type}")

                if similarity > best_similarity and similarity >= EMBEDDING_MATCH_THRESHOLD:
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

    def _build_search_query(
        self,
        query_embedding: np.ndarray,
        filters: Dict[str, Any],
        k: int,
        intent: str
    ) -> Dict[str, Any]:
        """
        Construct an Elasticsearch query based on detected intent and parsed filters.

        The method supports three retrieval strategies:
        1. STRUCTURED: Only use boolean filters (price, rooms, apartment type, etc.)
        2. SEMANTIC: Only use KNN vector search with optional boost features
        3. HYBRID: Combine KNN search with structured filters and boost clauses

        Feature handling includes:
        - High boost (5.0): Strongly prefer apartments with these district features
        - Medium boost (2.0): Moderately prefer apartments with these features  
        - Negative blocking: Exclude any apartments containing these features

        Args:
            query_embedding: Vector representation of the user query
            filters: Dictionary of parsed filters from _parse_query_for_filters()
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
            >>> search_body = retriever._build_search_query(
            ...     query_emb, filters, k=10, intent="hybrid"
            ... )
        """

        # -----------------------------------------------------------------------
        # CONSTANTS & CONFIGURATION
        # -----------------------------------------------------------------------
        # Handle data inconsistencies (e.g., 'ubahn' vs 'uban' in source data)
        FEATURE_ALIASES = {
            'ubahn hub': 'uban hub',  # Map correct spelling → actual value in index
        }

        # Boost multipliers for different feature importance levels
        HIGH_BOOST_MULTIPLIER = 5.0
        MEDIUM_BOOST_MULTIPLIER = 2.0

        # KNN parameters
        KNN_NUM_CANDIDATES = 300  # Number of candidates to consider before scoring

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
        # These filters are applied as hard constraints in the 'filter' context
        # (they don't affect scoring, only inclusion/exclusion)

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

        # Location query (constructed separately in _parse_query_for_filters)
        if "location_query" in filters:
            structured_filters.append(filters["location_query"])
            print(f"✓ Applied location query filter")

        # -----------------------------------------------------------------------
        # FEATURE BOOSTING (SHOULD CLAUSES)
        # -----------------------------------------------------------------------
        # These features improve relevance scores but don't exclude documents

        # HIGH BOOST FEATURES (e.g., "must have" expressed as strong preference)

        # ✅ HIGH BOOST FEATURES (keine must_have mehr!)
        if filters.get("district_features_high_boost"):
            for feature in filters["district_features_high_boost"]:
                # Apply aliases to handle data inconsistencies
                search_feature = FEATURE_ALIASES.get(feature, feature)
                should_clauses.append({
                    "term": {
                        "district_features.keyword": {
                            "value": search_feature,
                            "boost": HIGH_BOOST_MULTIPLIER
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
                            "boost": MEDIUM_BOOST_MULTIPLIER
                        }
                    }
                })
            print(
                f"🟡 MEDIUM BOOST applied: {filters['district_features_medium_boost']}")

        # -----------------------------------------------------------------------
        # NEGATIVE FEATURE BLOCKING (MUST NOT CLAUSES)
        # -----------------------------------------------------------------------
        # Documents containing ANY of these features are excluded entirely
        if filters.get("district_features_negative"):
            for feature in filters["district_features_negative"]:
                if feature and feature.strip():  # Skip empty strings
                    # Apply aliases for consistency with positive features
                    search_feature = FEATURE_ALIASES.get(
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

        # -----------------------------------------------------------------------
        # INTENT-SPECIFIC QUERY CONSTRUCTION
        # -----------------------------------------------------------------------

        # CASE 1: STRUCTURED ONLY - No vector search, just boolean logic
        if intent == "structured":
            search_body = {
                "query": {
                    "bool": {
                        "filter": structured_filters,           # Hard constraints
                        "must_not": must_not_clauses,           # Exclusions
                        "should": should_clauses,                # Boosting
                        "minimum_should_match": 0                # Should clauses optional
                    }
                },
                "size": k,
                "_source": {
                    # Don't return vectors
                    "excludes": ["embedding"]
                }
            }
            return search_body

        # -----------------------------------------------------------------------
        # KNN BASE CONFIGURATION (for semantic and hybrid)
        # -----------------------------------------------------------------------

        knn_query = {
            "field": "embedding",
            "query_vector": query_embedding,  # Using original query embedding
            # More candidates for hybrid reranking
            "k": k * 3 if intent == "hybrid" else k,
            "num_candidates": KNN_NUM_CANDIDATES,
        }

        # Build filters for KNN query
        if structured_filters or must_not_clauses:
            bool_filter = {}

            # MUST filters (structured filters like price, rooms, location)
            if structured_filters:
                bool_filter["must"] = structured_filters
                print(f"✅ KNN MUST filters: {len(structured_filters)}")

            # MUST NOT filters (negative features to exclude) - THIS IS CRITICAL!
            if must_not_clauses:
                bool_filter["must_not"] = must_not_clauses
                print(f"✅ KNN MUST NOT filters: {len(must_not_clauses)}")
                for clause in must_not_clauses:
                    feature = clause['term']['district_features.keyword']['value']
                    print(f"   ⛔ Active MUST NOT: '{feature}'")

            # ALWAYS set the bool filter, even if only must_not is present
            knn_query["filter"] = {"bool": bool_filter}
            print(f"🔍 KNN filter active with: {list(bool_filter.keys())}")

            # Extra debug for pure MUST_NOT cases (no structured filters)
            if not structured_filters and must_not_clauses:
                print(
                    f"   📌 Pure MUST_NOT filter with {len(must_not_clauses)} clauses")
        else:
            print("🔍 KNN without filters")

        # -----------------------------------------------------------------------
        # CASE 2: SEMANTIC ONLY - Pure vector search with optional boosts
        # -----------------------------------------------------------------------
        if intent == "semantic":
            search_body = {
                "knn": knn_query,
                "size": k,
                "_source": {
                    "excludes": ["embedding"]
                }
            }

            # Add boosting as a separate query clause for better scoring
            if should_clauses:
                search_body["query"] = {
                    "bool": {
                        "should": should_clauses,
                        "minimum_should_match": 0  # Optional boost only
                    }
                }
                print(f"✅ Added {len(should_clauses)} boost clauses")

            return search_body

        # -----------------------------------------------------------------------
        # CASE 3: HYBRID - Combine vector search with boolean boosting
        # -----------------------------------------------------------------------
        search_body = {
            "knn": knn_query,
            "size": k,
            "_source": {
                "excludes": ["embedding"]
            }
        }

        # Add feature boosting as separate query clause
        if should_clauses:
            search_body["query"] = {
                "bool": {
                    "should": should_clauses,
                    "minimum_should_match": 0  # Optional - doesn't affect recall
                }
            }
            print(f"✅ Hybrid: Added {len(should_clauses)} boost clauses")

        return search_body

    # -------------------------------------------------------------------------
    # RESULTS POST-PROCESSING
    # -------------------------------------------------------------------------

    def _format_results(self, res: Dict[str, Any], k: int) -> List[Dict[str, Any]]:
        """
        Convert Elasticsearch hits into a clean, de-duplicated list of apartments.
        """
        hits = res["hits"]["hits"]
        results, seen_apartment_ids = [], set()

        for hit in hits:
            src = hit["_source"]
            apartment_id = src["apartment_id"]

            if apartment_id in seen_apartment_ids:
                continue

            seen_apartment_ids.add(apartment_id)
            results.append({
                "apartment_id": apartment_id,
                "chunk_id": src.get("chunk_id"),
                "text": src.get("text"),
                "score": hit["_score"],
                "price": src.get("price"),
                "rooms": src.get("rooms"),
                "floor": src.get("floor"),
                "size": src.get("size"),
                "apt_type": src.get("apt_type"),
                "district": src.get("district"),
                "neighborhood": src.get("neighborhood"),
                "district_features": src.get("district_features", []),
                "geo": src.get("geo"),
            })

        return results[:k]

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
