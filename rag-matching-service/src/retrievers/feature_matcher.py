"""
Semantic feature matching for district-level features.
This module handles the semantic matching of natural language queries to
predefined district features using embedding-based similarity.
"""
import re
from typing import Dict, Any, List, Optional, Tuple, Set

import numpy as np
import json
from pathlib import Path
from ..embedding_service import EmbeddingService


class ContextualWeightCalculator:
    """
    Calculates contextual weights for feature categories based on query intent
    and predefined conflict relationships.

    This class implements a sophisticated weighting system that:
    1. Starts with base weights from configuration
    2. Boosts primary categories (high similarity to query)
    3. Applies penalties for categories that conflict with primary ones
    4. Handles negative intent by reducing non-essential categories
    5. Normalizes weights to prevent extreme values
    """

    def __init__(self, config_path: Path):
        """
        Initialize with feature categories from config.

        Args:
            config_path: Path to feature_categories.json containing category definitions
                        and conflict relationships
        """
        # Load feature categories configuration
        with open(config_path / "feature_categories.json", "r", encoding="utf-8") as f:
            self.categories = json.load(f)

        # Build bidirectional conflict matrix from category definitions
        self.conflicts = self._build_conflict_matrix()

        # Extract base weights from config (default to 1.0 if not specified)
        self.base_weights = {
            cat: data.get("weight_boost", 1.0)
            for cat, data in self.categories.items()
        }

        print(
            f"✅ Loaded {len(self.categories)} categories with conflict relationships")

    def _build_conflict_matrix(self) -> Dict[str, Set[str]]:
        """
        Build bidirectional conflict matrix from categories.

        Takes the one-way conflict definitions from config and makes them
        bidirectional for easier lookup.

        Returns:
            Dict[str, Set[str]]: Mapping from category to set of conflicting categories
        """
        conflicts = {}

        # Initialize conflicts from category definitions
        for category, data in self.categories.items():
            conflicts[category] = set(data.get("conflicts_with", []))

        # Make conflicts bidirectional
        for cat1, cat2_set in list(conflicts.items()):
            for cat2 in cat2_set:
                if cat2 in conflicts:
                    conflicts[cat2].add(cat1)
                else:
                    conflicts[cat2] = {cat1}

        return conflicts

    def calculate_weights(
        self,
        selected_categories: List[Tuple[str, float, List[str]]],
        user_wants_negative: bool,
        query_lower: str
    ) -> Dict[str, float]:
        """
        Calculate contextual weights for categories based on multiple factors.

        Weighting Strategy:
        1. Start with base weights from configuration
        2. Separate primary (similarity >= 0.5) and secondary categories
        3. Boost primary categories based on similarity score
        4. Apply heavy penalties to categories that conflict with primary ones
        5. Moderately boost non-conflicting secondary categories
        6. If negative intent, heavily reduce all non-essential categories
        7. Normalize to prevent extreme values (max 3.0)

        Args:
            selected_categories: List of (category, similarity, features) tuples
            user_wants_negative: Whether user expressed negative intent
            query_lower: Lowercase query for keyword analysis

        Returns:
            Dict[str, float]: Final weights for each category
        """
        # Start with base weights from configuration
        weights = self.base_weights.copy()

        # Separate primary (high confidence) and secondary categories
        primary_categories = []
        secondary_categories = []

        for category, similarity, _ in selected_categories:
            if similarity >= 0.5:  # High confidence threshold
                primary_categories.append((category, similarity))
            else:
                secondary_categories.append((category, similarity))

        print(f"\n⚖️ CONTEXTUAL WEIGHTING:")
        print(f"   Primary categories: {[c for c,_ in primary_categories]}")
        print(
            f"   Secondary categories: {[c for c,_ in secondary_categories]}")

        # ---------------------------------------------------------------------
        # STEP 1: Boost primary categories based on similarity
        # ---------------------------------------------------------------------
        for category, similarity in primary_categories:
            # Higher similarity = higher boost (1.5x to 2.0x)
            boost = 1.0 + similarity
            weights[category] *= boost
            print(f"   ⬆️ Increased weight for {category}: x{boost:.2f}")

        # ---------------------------------------------------------------------
        # STEP 2: Apply conflict penalties
        # ---------------------------------------------------------------------
        # Check if this category conflicts with any primary category
        all_primary = {cat for cat, _ in primary_categories}

        for category in weights:
            # Check if this category conflicts with any primary category
            conflicts_with_primary = any(
                primary in self.conflicts.get(category, set())
                for primary in all_primary
            )

            if conflicts_with_primary and category not in all_primary:
                # Conflicting non-primary categories get 80% reduction
                penalty = 0.2
                weights[category] *= penalty
                print(f"   ⬇️ Conflict with primary: {category} ×{penalty}")

        # ---------------------------------------------------------------------
        # STEP 3: Handle secondary categories with conflict checking
        # ---------------------------------------------------------------------
        for category, similarity in secondary_categories:
            if category in all_primary:
                continue  # Already handled as primary

            # Check if secondary conflicts with any primary category
            conflicts_with_primary = any(
                primary in self.conflicts.get(category, set())
                for primary in all_primary
            )

            if not conflicts_with_primary:
                # No conflict - moderate boost (1.2x to 1.5x)
                boost = 1.0 + (similarity * 0.5)
                weights[category] *= boost
                print(
                    f"   📈 Moderate boost for secondary {category}: x{boost:.2f}")
            else:
                # Conflicts with primary - 50% penalty
                weights[category] *= 0.5
                print(
                    f"   📉 Secondary {category} conflicts with primary → x0.5")

        # ---------------------------------------------------------------------
        # STEP 4: Apply negative intent penalty
        # ---------------------------------------------------------------------
        if user_wants_negative:
            # Keep only essential categories (primary ones)
            essential = {cat for cat, _ in primary_categories}
            for category in weights:
                if category not in essential:
                    weights[category] *= 0.1  # 90% reduction for non-essential
            print(f"   ⚠️ Negative intent: non-essential categories heavily reduced")

        # ---------------------------------------------------------------------
        # STEP 5: Normalize weights to prevent extreme values
        # ---------------------------------------------------------------------
        max_weight = max(weights.values())
        if max_weight > 3.0:
            # Scale down if too high (max 3.0)
            scale = 3.0 / max_weight
            for category in weights:
                weights[category] *= scale
            print(f"   📊 Weight normalization: scale={scale:.2f}")

        return weights


class SmartRuleApplier:
    """
    Applies smart rules for feature incompatibilities based on category confidence and context.

    These rules prevent incompatible feature combinations by automatically
    blocking features that conflict with the user's apparent intent.
    Rules are applied only when confidence is high to avoid false positives.

    Key Rules:
        - High safety confidence → automatically block nightlife features
        - High family-friendly confidence → automatically block nightlife features
        - High elderly-friendly confidence → automatically block nightlife features
    """

    def __init__(self):
        # Confidence thresholds for automatic blocking
        self.SAFETY_HIGH_CONFIDENCE = 0.6      # Safety category threshold
        self.FAMILY_HIGH_CONFIDENCE = 0.55     # Family-friendly category threshold
        self.ELDERLY_HIGH_CONFIDENCE = 0.6     # Elderly-friendly category threshold

        # Nightlife features to block when incompatible contexts are detected
        self.NIGHTLIFE_FEATURES = [
            'active nightlife',
            'many evening venues',
            'many late venues',
            'dining and drinks hub',
            'good venue selection'
        ]

        # Context keywords for sensitive user groups
        self.ELDERLY_KEYWORDS = ['ältere', 'senior',
                                 'old', 'elderly', 'rentner', 'pensionär']
        self.FAMILY_KEYWORDS = ['kind', 'familie',
                                'family', 'children', 'kid', 'child']
        self.SAFETY_KEYWORDS = ['safe', 'sicher', 'security', 'crime']

    def apply_smart_rules(
        self,
        selected_categories_with_scores: List[tuple],
        filters: Dict[str, Any],
        query: str,
        negative_features: List[str],
        user_wants_nightlife: bool
    ) -> None:
        """
        Apply intelligent blocking rules based on category confidence and context.

        Rules are applied only when confidence is high enough to avoid
        incorrectly blocking features that might actually be relevant.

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
        # Detect context from query keywords
        query_lower = query.lower()

        has_elderly_context = any(
            keyword in query_lower for keyword in self.ELDERLY_KEYWORDS)
        has_family_context = any(
            keyword in query_lower for keyword in self.FAMILY_KEYWORDS)
        has_safety_context = any(
            keyword in query_lower for keyword in self.SAFETY_KEYWORDS)

        print(f"\n🛡️  SMART RULE EVALUATION:")
        if has_elderly_context or has_family_context or has_safety_context:
            print(f"   Context detected: "
                  f"{'elderly ' if has_elderly_context else ''}"
                  f"{'family ' if has_family_context else ''}"
                  f"{'safety ' if has_safety_context else ''}")

        # ---------------------------------------------------------------------
        # DEFINIERE VERSCHIEDENE LEVEL VON NIGHTLIFE-FEATURES
        # ---------------------------------------------------------------------
        SEVERE_NIGHTLIFE = [
            'active nightlife',
            'many late venues',
            'many bars'
        ]

        MODERATE_NIGHTLIFE = [
            'many evening venues',
            'dining and drinks hub',
            'good venue selection'
        ]
        # ---------------------------------------------------------------------
        # Apply rules for each selected category
        # ---------------------------------------------------------------------
        for category, score in selected_categories_with_scores:
            '''# RULE 1: Safety context → block nightlife
            if category == 'safety':
                if score >= self.SAFETY_HIGH_CONFIDENCE or has_safety_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(safety confidence: {score:.3f}"
                          f"{' + explicit context' if has_safety_context else ''})")

                    # Initialize negative features list if needed
                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    # Add all nightlife features to negatives
                    for feature in SEVERE_NIGHTLIFE:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)

             # RULE 2: Family-friendly context → block nightlife
            elif category == 'family_friendly':
                if score >= self.FAMILY_HIGH_CONFIDENCE or has_family_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(family confidence: {score:.3f}"
                          f"{' + explicit context' if has_family_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in SEVERE_NIGHTLIFE:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)

                    if score > 0.7:
                        for feature in MODERATE_NIGHTLIFE:
                            if feature not in filters['district_features_negative']:
                                filters['district_features_negative'].append(
                                    feature)
                                if feature not in negative_features:
                                    negative_features.append(feature)
                        print(
                            f"      ⚠️  Also blocking moderate nightlife (high confidence)")
                    else:
                        print(
                            f"      ✅ Keeping moderate nightlife (cafes, dining) available")

            # RULE 3: Elderly-friendly context → block nightlife
            elif category == 'elderly_friendly':
                if score >= self.ELDERLY_HIGH_CONFIDENCE or has_elderly_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(elderly confidence: {score:.3f}"
                          f"{' + explicit context' if has_elderly_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in SEVERE_NIGHTLIFE:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)'''

            # RULE 4: Family-friendly context → minimum 2 rooms
            if category == 'family_friendly':
                if score >= self.FAMILY_HIGH_CONFIDENCE or has_family_context:
                    if 'rooms' not in filters:  # nur wenn User nicht explizit Zimmer angegeben hat
                        filters['rooms__gte'] = 2.0
                        print(f"   🏠 SMART RULE: Family context → minimum 2 rooms")

            # RULE 5: Elderly-friendly context → maximum floor 2
            elif category == 'elderly_friendly':
                if score >= self.ELDERLY_HIGH_CONFIDENCE or has_elderly_context:
                    # nur wenn User nicht explizit Etage angegeben hat
                    if 'floor__max' not in filters and 'floor_min' not in filters:
                        filters['floor__lte'] = 2
                        print(f"   🏢 SMART RULE: Elderly context → max floor 2")

        # Summary of applied rules
        if filters.get('district_features_negative'):
            print(f"\n   📊 SMART RULES RESULT: {len(filters['district_features_negative'])} "
                  f"negative features total")
            print(f"   Blocked: {filters['district_features_negative']}")


class FeatureMatcher:
    """
    Performs semantic matching of district-level features from natural language queries.

    This is the core component for understanding what district features users are
    looking for. It uses embedding-based similarity to match query phrases against
    predefined feature categories.

    Features:
        - Query phrase extraction (splitting query into meaningful chunks)
        - Category-level matching (finding relevant feature categories)
        - Feature extraction with polarity classification (positive/negative)
        - Smart incompatibility rules (auto-blocking conflicting features)
        - Contextual weight calculation (adjusting importance based on intent)

    The extracted features are stored in the filters dictionary for later use in
    Elasticsearch queries:
        - district_features_high_boost: Top positive features (boost=5.0)
        - district_features_medium_boost: Secondary positive features (boost=2.0)
        - district_features_negative: Features to exclude (must_not)
    """

    def __init__(
        self,
        embedder: EmbeddingService,
        feature_to_embedding: Dict[str, np.ndarray],
        feature_polarity: Dict[str, str],
        feature_categories: Dict[str, Any],
        category_embeddings: Dict[str, np.ndarray],
        cosine_similarity_func,
        config_path: Path
    ):
        """
        Initialize the FeatureMatcher with all required components.

        Args:
            embedder: EmbeddingService instance for text-to-vector conversion
            feature_to_embedding: Precomputed feature embeddings for direct matching
            feature_polarity: Polarity mapping for features (positive/negative/neutral)
            feature_categories: Feature categories data with feature lists
            category_embeddings: Precomputed category embeddings for category matching
            cosine_similarity_func: Function to compute cosine similarity between vectors
            config_path: Path to configuration files for weight calculator
        """
        self.embedder = embedder
        self.feature_to_embedding = feature_to_embedding
        self.FEATURE_POLARITY = feature_polarity
        self.feature_categories = feature_categories
        self.category_embeddings = category_embeddings
        self.cosine_similarity = cosine_similarity_func
        self.smart_rule_applier = SmartRuleApplier()
        self.weight_calculator = ContextualWeightCalculator(config_path)

        # ---------------------------------------------------------------------
        # Constants for query processing
        # ---------------------------------------------------------------------
        # Words to filter out during phrase extraction (structural terms, articles, etc.)
        self.FILTER_WORDS = {
            'zimmer', 'room', 'bedroom', 'apartment', 'wohnung', 'flat',
            'studio', 'loft', 'haus', 'house', 'maisonette', 'penthouse', 'bungalow',
            'bis', 'under', 'eur', 'euro',
            'good', 'guter', 'gute', 'great',
            'i', 'want', 'need', 'looking', 'for', 'ich', 'brauche', 'suche',
            'a', 'an', 'the', 'der', 'die', 'das', 'ein', 'eine',
            'my', 'mein', 'meine', 'our', 'unser',
        }
        # Keywords indicating positive intent toward features
        self.POSITIVE_INTENT_KEYWORDS = [
            "with", "has", "good", "great", "excellent", "and", "und", "near",
            "close to", "nahe", "nearby", "nice", "want", "need", "mit"
        ]
        # Keywords indicating negative intent (avoidance of features)
        self.NEGATIVE_INTENT_KEYWORDS = [
            "without", "no", "not", "avoid", "bad", "poor", "lack", "ohne",
            "kein", "nicht"
        ]
        # Keywords specifically related to nightlife (for context detection)
        self.NIGHTLIFE_KEYWORDS = [
            "nightlife", "nachtleben", "bars", "clubs", "party", "ausgehen",
            "evening", "late", "venues", "abend"
        ]

        self.category_keywords = {}
        for category, data in feature_categories.items():
            # Extrahiere Keywords aus descriptions
            descriptions = data.get("descriptions", [])
            keywords = []
            for desc in descriptions:
                # Füge jedes description-Wort als Keyword hinzu
                words = desc.lower().split()
                keywords.extend(words)

            # Entferne Duplikate und kurze Wörter
            keywords = list(set([k for k in keywords if len(k) >= 3]))
            self.category_keywords[category] = list(set(keywords))
        print(
            f"✅ Extracted keywords for {len(self.category_keywords)} categories")  # evtl. hilfreich und muss nicht gelöscht werden

        # Thresholds for matching decisions
        # Minimum similarity to consider query feature-relevant
        self.FEATURE_RELEVANCE_THRESHOLD = 0.35
        self.DIRECT_MATCH_THRESHOLD = 0.5  # Threshold for direct feature matches

    def is_feature_relevant_query(self, query: str) -> Tuple[bool, float]:
        """
        Dynamically detect if a query is feature-related using semantic understanding.

        This method determines whether a user query should trigger feature-based
        matching or if it's purely about structural filters (price, rooms, etc.).
        The approach combines heuristic rules with semantic similarity to avoid
        hard-coded keyword lists while maintaining high accuracy.

        Decision Logic:
        1. Heuristic exclusion: Short queries with only filter keywords → not relevant
        2. Explicit intent detection: Presence of positive/negative intent keywords → relevant
        3. Semantic analysis: Compare query against feature category embeddings
        4. Threshold-based decision: Relevant if similarity >= FEATURE_RELEVANCE_THRESHOLD

        Args:
            query: The raw user query string

        Returns:
            Tuple[bool, float]: (is_relevant, confidence_score)
                - is_relevant: True if query appears to request specific features
                - confidence_score: Similarity score to best matching category (0.0-1.0)
        """
        query_lower = query.lower()
        words = query_lower.split()

        # ---------------------------------------------------------------------
        # 1️⃣ HEURISTIC EXCLUSION: Filter-only queries
        # ---------------------------------------------------------------------
        if len(words) <= 3:
            non_number_words = [
                w for w in words if not any(c.isdigit() for c in w)]

            filter_only_vocabulary = {
                'room', 'rooms', 'bedroom', 'zimmer', 'apartment', 'flat',
                'wohnung', 'studio', 'loft', 'haus', 'house', 'wg',
                'efficiency', 'maisonette', 'penthouse', 'bungalow',
                'under', 'bis', 'max', 'unter', 'eur', 'euro',
                'sqm', 'qm'
            }

            if all(w in filter_only_vocabulary for w in non_number_words):
                print(f"✓ Query contains only filter keywords - NO feature matching")
                return False, 0.0

        # ---------------------------------------------------------------------
        # 2️⃣ EXPLICIT INTENT DETECTION: High-confidence feature indicators
        # ---------------------------------------------------------------------
        explicit_intent_indicators = self.POSITIVE_INTENT_KEYWORDS + \
            self.NEGATIVE_INTENT_KEYWORDS
        has_explicit_indicator = any(
            indicator in query_lower for indicator in explicit_intent_indicators
        )

        if has_explicit_indicator:
            print(f"✓ Explicit feature intent detected - activating feature matching")
            return True, 1.0

        # ---------------------------------------------------------------------
        # 3️⃣ SEMANTIC ANALYSIS: Compare query against feature categories
        # ---------------------------------------------------------------------
        query_embedding = self.embedder.embed_text(query)

        max_category_similarity = 0.0
        best_matching_category = None

        for category, category_embedding in self.category_embeddings.items():
            similarity = self.cosine_similarity(
                query_embedding, category_embedding)
            if similarity > max_category_similarity:
                max_category_similarity = similarity
                best_matching_category = category

        # ---------------------------------------------------------------------
        # 4️⃣ THRESHOLD-BASED DECISION
        # ---------------------------------------------------------------------
        is_feature_relevant = max_category_similarity >= self.FEATURE_RELEVANCE_THRESHOLD

        if is_feature_relevant:
            print(f"✓ Feature-relevant query detected (best category: '{best_matching_category}', "
                  f"similarity: {max_category_similarity:.3f})")
        else:
            print(
                f"✓ Non-feature query (max category similarity: {max_category_similarity:.3f})")

        return is_feature_relevant, max_category_similarity

    def match_district_features_semantic(
        self,
        query: str,
        filters: Dict[str, Any],
        category_threshold: float = 0.40,
        max_categories: int = 3,
        max_features_per_category: int = 3,
    ) -> Tuple[Dict[str, Any], Dict[str, float], List[str]]:
        """
        Perform dynamic semantic matching of district-level features from natural language queries.

        This is the main entry point for feature matching. It implements a multi-stage
        pipeline to extract relevant district features from user queries.

        Pipeline Steps:
        1. Extract meaningful phrases from query (removing filter words)
        2. Rank categories for each phrase using embedding similarity
        3. Aggregate category scores across phrases (max pooling)
        4. Select top categories above threshold
        5. Extract features from selected categories
        6. Classify features as positive or negative based on intent
        7. Auto-block negative features from same categories
        8. Apply smart incompatibility rules
        9. Apply contextual weights to features
        10. Populate filters for Elasticsearch

        Args:
            query: Raw user query string (e.g., "quiet apartment near park with good transport")
            filters: Filter dictionary to populate with extracted features
            category_threshold: Minimum similarity score for category selection (default: 0.40)
            max_categories: Maximum number of categories to consider (default: 3)
            max_features_per_category: Maximum features to extract per category (default: 3)

        Returns:
            Tuple containing:
                - Updated filters dictionary with feature lists
                - Dictionary mapping features to their contextual weights
                - List of negative features to exclude
        """

        '''feature_weights: Dict[str, float] = {}
        negative_features: List[str] = []
        # ---------------------------------------------------------------------
        # EARLY EXIT CONDITIONS
        # ---------------------------------------------------------------------
        if not self.feature_to_embedding:
            print("⚠️ No feature embeddings available")
            return filters, feature_weights, negative_features

        is_relevant, _ = self.is_feature_relevant_query(query)
        if not is_relevant:
            print("⚠️ Query not feature-relevant")
            return filters, feature_weights, negative_features
        '''                                                               # <= die neue version,
        # =>die alte verson:
        # ---------------------------------------------------------------------
        # EARLY EXIT CONDITIONS
        # ---------------------------------------------------------------------
        if not self.feature_to_embedding:
            print("⚠️ No feature embeddings available")
            return filters, {}, []

        is_relevant, _ = self.is_feature_relevant_query(query)
        if not is_relevant:
            print("⚠️ Query not feature-relevant")
            return filters, {}, []                                            # <= die alte
        # ---------------------------------------------------------------------
        # INTENT DETECTION
        # ---------------------------------------------------------------------
        query_lower = query.lower()
        query_emb = self.embedder.embed_text(query)

        user_wants_positive = any(
            keyword in query_lower for keyword in self.POSITIVE_INTENT_KEYWORDS
        )
        user_wants_negative = any(
            keyword in query_lower for keyword in self.NEGATIVE_INTENT_KEYWORDS
        )
        user_wants_nightlife = any(
            keyword in query_lower for keyword in self.NIGHTLIFE_KEYWORDS
        )

        # =========================================================================
        # STEP 1: QUERY PHRASE EXTRACTION
        # =========================================================================
        phrases = self._extract_meaningful_phrases(query_lower)
        if not phrases:
            return filters, {}, []  # feature_weights, negative_features

        # =========================================================================
        # STEP 2: PHRASE-LEVEL CATEGORY RANKING
        # =========================================================================
        phrase_category_scores = self._rank_categories_per_phrase(phrases)

        # =========================================================================
        # STEP 3: AGGREGATE CATEGORY SCORES ACROSS PHRASES
        # =========================================================================
        final_category_scores = self._aggregate_category_scores(
            phrase_category_scores)

        print("\n--- FINAL CATEGORY RANKING (aggregated across phrases) ---")
        for category, similarity in list(final_category_scores.items())[:10]:
            print(f"{category:25} similarity: {similarity:.3f}")

        # =========================================================================
        # STEP 4: SELECT TOP CATEGORIES
        # =========================================================================
        selected_categories = self._select_top_categories(
            final_category_scores,
            category_threshold,
            max_categories,
            user_wants_positive,
            user_wants_negative
        )

        if not selected_categories:
            print(f"✓ No categories above threshold {category_threshold:.3f}")
            return filters, {}, []  # feature_weights, negative_features

        # =========================================================================
        # STEP 5: EXTRACT FEATURES FROM SELECTED CATEGORIES
        # =========================================================================
        feature_scores = self._extract_features(
            selected_categories,
            query_emb,
            max_features_per_category
        )

        if not feature_scores:
            print("✓ No features extracted from selected categories")
            return filters, {}, []  # = >. neue version feature_weights, negative_features

        # =========================================================================
        # STEP 6: CLASSIFY FEATURES AS POSITIVE OR NEGATIVE
        # =========================================================================
        all_positive_features, negative_features = self._classify_features(
            feature_scores, user_wants_negative
        )

        # =========================================================================
        # STEP 7: AUTO-BLOCK NEGATIVES FROM SAME CATEGORIES
        # =========================================================================
        if all_positive_features and selected_categories:
            primary_categories = [cat for cat, sim,
                                  _ in selected_categories if sim >= 0.6]
            negative_features = self._auto_block_negatives(
                selected_categories, negative_features, primary_categories
            )
        # ---------------------------------------------------------------------
        # STEP 8: APPLY CONTEXTUAL WEIGHTS TO FEATURES
        # ---------------------------------------------------------------------
        if all_positive_features and selected_categories:
            # Calculate contextual weights for categories
            category_weights = self.weight_calculator.calculate_weights(
                selected_categories, user_wants_negative, query_lower
            )

            # Apply weights to individual features
            weighted_features = self._apply_weights_to_features(
                dict(all_positive_features),
                category_weights,
                selected_categories
            )

            # Re-sort features by weighted score
            all_positive_features = sorted(
                weighted_features.items(),
                key=lambda x: x[1],
                reverse=True
            )

            print(f"\n📊 FINAL RANKING (with contextual weights):")
            for feature, score in all_positive_features[:5]:
                print(f"   {feature}: {score:.3f}")

        # =========================================================================
        # STEP 9: APPLY SMART INCOMPATIBILITY RULES
        # =========================================================================
        self.smart_rule_applier.apply_smart_rules(
            selected_categories_with_scores=[
                (category, similarity) for category, similarity, _ in selected_categories
            ],
            filters=filters,
            query=query,
            negative_features=negative_features,
            user_wants_nightlife=user_wants_nightlife
        )

        # =========================================================================
        # STEP 10: POPULATE FILTERS FOR ELASTICSEARCH
        # =========================================================================
        self._populate_filters(
            filters, all_positive_features, negative_features)

        # Build feature weights dictionary
        feature_weights = {}
        if all_positive_features:
            for feature, weighted_score in all_positive_features:
                feature_weights[feature] = weighted_score

        # Negative features get weight 0.0 (exclude completely)
        for feature in negative_features:
            feature_weights[feature] = 0.0

        return filters, feature_weights, negative_features

    def _extract_meaningful_phrases(self, query_lower: str) -> List[str]:
        """
        Extract meaningful phrases from the query by removing filter words and separators.

        Splits the query on common separators (commas, "and", "with", etc.) and
        removes structural words that don't carry semantic meaning about features.

        Args:
            query_lower: Lowercase version of the user query

        Returns:
            List[str]: List of cleaned, meaningful phrases
        """
        phrases = []
        separators = r'[,]|\s+und\s+|\s+and\s+|\s+with\s+|\s+mit\s+'
        raw_phrases = re.split(separators, query_lower)

        compound_terms = {
            'verkehrsanbindung': 'public transport',  # Direkte Zuordnung
            'verkehrs anbindung': 'public transport',
            'nahverkehr': 'public transport',
            'öffentliche verkehrsmittel': 'public transport',
        }

        # Prüfe zuerst auf zusammengesetzte Begriffe
        for term, category in compound_terms.items():
            if term in query_lower:
                print(
                    f"✓ Compound term detected: '{term}' → maps to {category}")
                # Direkt als Phrase hinzufügen
                phrases.append(term)
                # Bei spezifischen Begriffen nur diese eine Phrase verwenden
                return [term]

        for raw_phrase in raw_phrases:
            phrase = raw_phrase.strip()
            phrase_words = []

            # Filter out stop words, numbers, and short words
            for word in phrase.split():
                if (word not in self.FILTER_WORDS and
                    not word.isdigit() and
                        len(word) >= 2):
                    phrase_words.append(word)

            if phrase_words:
                cleaned_phrase = ' '.join(phrase_words)
                if len(cleaned_phrase) >= 2:
                    phrases.append(cleaned_phrase)

        print(f"\n🔍 Extracted meaningful phrases: {phrases}")

        # Fallback: If no phrases remain, use the cleaned full query
        if not phrases:
            cleaned_full = ' '.join([
                word for word in query_lower.split()
                if word not in self.FILTER_WORDS and not word.isdigit() and len(word) > 2
            ])

            if cleaned_full and len(cleaned_full) > 3:
                phrases = [cleaned_full]
                print(f"   → Fallback to cleaned full query: '{cleaned_full}'")
            else:
                print("   → No valid phrases to analyze - exiting")
        return phrases

    def _rank_categories_per_phrase(self, phrases: List[str]) -> Dict[str, List]:
        """
        Rank categories for each extracted phrase using embedding similarity.

        For each phrase, compute similarity against all category embeddings and
        return sorted list of (category, similarity) pairs.

        Args:
            phrases: List of cleaned query phrases

        Returns:
            Dict[str, List]: Mapping from phrase to list of (category, similarity) tuples
        """
        phrase_category_scores = {}

        for phrase in phrases:
            phrase_embedding = self.embedder.embed_text(phrase)
            phrase_scores = []

            keyword_matches = {}
            phrase_lower = phrase.lower()

            for category, keywords in self.category_keywords.items():
                for keyword in keywords:
                    if keyword in phrase_lower:
                        keyword_matches[category] = keyword_matches.get(
                            category, 0) + 1
                        print(
                            f"✓ Keyword match for '{phrase}': {category} (keyword: '{keyword}')")
                        break  # Nur ein Keyword pro Kategorie zählen

            for category, category_embedding in self.category_embeddings.items():
                similarity = self.cosine_similarity(
                    phrase_embedding, category_embedding)
                # Boost basierend auf Keyword-Matches
                if category in keyword_matches:
                    match_count = keyword_matches[category]
                    # Je mehr Keyword-Matches, desto höher der Boost
                    boost = 1.0 + (match_count * 0.2)
                    similarity = min(1.0, similarity * boost)
                    print(
                        f"   ⚡ BOOSTED {category}: {similarity:.3f} (boost: {boost:.1f}x)")

                phrase_scores.append((category, similarity))

            phrase_scores.sort(key=lambda x: x[1], reverse=True)
            phrase_category_scores[phrase] = phrase_scores

            # Debug output
            print(f"\nPhrase: '{phrase}'")
            print(f"  Top 3 matching categories:")
            for category, similarity in phrase_scores[:3]:
                print(f"    - {category}: {similarity:.3f}")

        return phrase_category_scores

    def _aggregate_category_scores(self, phrase_category_scores: Dict) -> Dict[str, float]:
        """
        Aggregate category scores across phrases using max pooling.

        Takes the maximum similarity score for each category across all phrases,
        ensuring that the strongest match for each category is preserved.

        Args:
            phrase_category_scores: Mapping from phrases to category scores

        Returns:
            Dict[str, float]: Aggregated category scores sorted by value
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
        return dict(sorted(final_category_scores.items(), key=lambda x: x[1], reverse=True))

    def _select_top_categories(
        self,
        final_category_scores: Dict[str, float],
        category_threshold: float,
        max_categories: int,
        user_wants_positive: bool,
        user_wants_negative: bool
    ) -> List[Tuple]:
        """
        Select top categories above threshold with intent-based adjustment.

        Adjusts threshold based on user intent:
            - Negative intent: Lower threshold to catch more potential negatives
            - Positive intent: Slightly lower threshold to be more inclusive

        Args:
            final_category_scores: Aggregated category scores
            category_threshold: Base threshold for category selection
            max_categories: Maximum number of categories to select
            user_wants_positive: Whether user expressed positive intent
            user_wants_negative: Whether user expressed negative intent

        Returns:
            List[Tuple]: List of (category, similarity, features) for selected categories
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
        for category, similarity in final_category_scores.items():
            if similarity >= effective_threshold and len(selected_categories) < max_categories:
                features = self.feature_categories[category]['features']
                selected_categories.append((category, similarity, features))

        if selected_categories:
            print(f"\n✅ SELECTED CATEGORIES (Top {len(selected_categories)}):")
            for category, similarity, _ in selected_categories:
                print(f"  - {category}: {similarity:.3f}")

        return selected_categories

    def _extract_features(
        self,
        selected_categories: List[Tuple],
        query_emb: np.ndarray,
        max_features_per_category: int = 3  # ← Изменено с None на 3
    ) -> Dict[str, float]:
        """
        Extract features from selected categories and add direct matches.

        Features are extracted with different strategies:
            - Primary categories (similarity >= 0.6): Take ALL features
            - Secondary categories: Take top N features (max_features_per_category)
            - Direct feature matches: Boost similarity and add if above threshold

        Args:
            selected_categories: List of (category, similarity, features) tuples
            query_emb: Query embedding for direct matching
            max_features_per_category: Maximum features to extract from secondary categories

        Returns:
            Dict[str, float]: Mapping from feature to base similarity score
        """
        feature_scores = {}

        # Identify primary categories based on high similarity
        primary_categories = [cat for cat, sim,
                              _ in selected_categories if sim >= 0.6]

        print(f"\n📊 Primary categories (sim >= 0.6): {primary_categories}")

        # Add features from selected categories
        for category, category_similarity, features in selected_categories:
            feature_weights_config = self.feature_categories[category].get(
                'feature_weights', {})
            if category in primary_categories:
                # Primary categories: take ALL features
                limit = len(features)
                print(f"\n📌 PRIMARY {category}: all {limit} features")
            else:
                # Secondary categories: take only top N features
                limit = max_features_per_category
                print(f"\n📌 Secondary {category}: top-{limit} features")

            for feature in features[:limit]:
                # Hierarchie-Gewicht aus Config (default 1.0)
                hierarchy_weight = feature_weights_config.get(feature, 1.0)

                # Features mit Gewicht 0.0 → automatisch negativ
                if hierarchy_weight == 0.0:
                    continue  # Wird von _auto_block_negatives geblockt

                weighted_score = category_similarity * hierarchy_weight
                feature_scores[feature] = weighted_score
                print(
                    f"   + {feature} (sim: {category_similarity:.3f} × hierarchy: {hierarchy_weight} = {weighted_score:.3f})")

        # Add direct feature matches (boosted by 1.2x)
        for feature, feature_embedding in self.feature_to_embedding.items():
            direct_similarity = self.cosine_similarity(
                query_emb, feature_embedding)

            if direct_similarity >= 0.5:
                if feature in feature_scores:
                    feature_scores[feature] = max(
                        feature_scores[feature], direct_similarity * 1.2)
                else:
                    feature_scores[feature] = direct_similarity * 1.2
                print(
                    f"  ⭐ Direct feature match: {feature} (similarity: {direct_similarity:.3f})")

        return feature_scores

    def _classify_features(
        self,
        feature_scores: Dict[str, float],
        user_wants_negative: bool
    ) -> Tuple[List, List]:
        """
        Classify features as positive or negative based on user intent and feature polarity.

        This method determines which features should be boosted (positive) and which
        should be excluded (negative) based on:
            - User intent (positive vs negative query)
            - Predefined feature polarity from configuration

        Args:
            feature_scores: Dictionary mapping features to their similarity scores
            user_wants_negative: Boolean indicating if user expressed negative intent
                            (e.g., "without nightlife", "no bars")

        Returns:
            Tuple containing:
                - List of (feature, score) for positive features to boost
                - List of feature names to exclude (negative features)

        Behavior:
            - If user_wants_negative = True: ALL matched features are treated as negatives
            (user wants to avoid everything they mentioned)
            - If user_wants_negative = False: Features are split based on polarity:
                * "negative" polarity → added to exclusion list
                * "positive" or unknown → added to positive features list
        """
        # Sort features by similarity score (highest first)
        sorted_features = sorted(
            feature_scores.items(), key=lambda x: x[1], reverse=True)

        all_positive_features = []
        negative_features = []

        # ---------------------------------------------------------------------
        # CASE 1: User explicitly wants to avoid features
        # ---------------------------------------------------------------------
        if user_wants_negative:
            print("🔴 NEGATIVE INTENT DETECTED - blocking all matched features")
            for feature, _ in sorted_features:
                negative_features.append(feature)

        # ---------------------------------------------------------------------
        # CASE 2: Normal/positive intent - use polarity from configuration
        # ---------------------------------------------------------------------
        else:
            # Normal/positive intent: separate by polarity
            for feature, score in sorted_features:
                # Get polarity from config, default to "positive" if not specified
                polarity = self.FEATURE_POLARITY.get(feature, "positive")

                if polarity == "negative":
                    negative_features.append(feature)
                else:
                    all_positive_features.append((feature, score))

        return all_positive_features, negative_features

    def _auto_block_negatives(
        self,
        selected_categories: List[Tuple[str, float, List[str]]],
        negative_features: List[str],
        primary_categories: List[str],
    ) -> List[str]:
        """
        Automatically block negative features that belong to the same categories
        as highly relevant positive features.

        This implements a smart filtering rule: if a user shows strong interest in
        a category (primary category with similarity >= 0.6), we automatically block
        any negative features within that same category to ensure consistency.

        Example:
            If user strongly wants "family_friendly" (primary category) and that
            category contains both positive features ("playground") and negative
            features ("nightlife"), we auto-block "nightlife" even if not explicitly
            mentioned.

        Args:
            selected_categories: List of (category, similarity, features) for selected categories
            negative_features: Current list of negative features (will be extended)
            primary_categories: List of categories with similarity >= 0.6

        Returns:
            List[str]: Updated list of negative features with auto-blocked additions
        """
        print(
            f"🛡️  Auto-blocking negative features from PRIMARY categories: {primary_categories}")

        all_relevant_categories = primary_categories.copy()
        for cat, sim, _ in selected_categories:
            if sim >= 0.5 and cat not in all_relevant_categories:
                all_relevant_categories.append(cat)

        for category in all_relevant_categories:
            category_features = self.feature_categories[category]['features']
            for feature in category_features:
                polarity = self.FEATURE_POLARITY.get(feature, "positive")
                if polarity == "negative" and feature not in negative_features:
                    negative_features.append(feature)
                    print(f"   ⛔ Auto-blocked from {category}: {feature}")

        return negative_features

    def _apply_weights_to_features(
        self,
        feature_scores: Dict[str, float],
        category_weights: Dict[str, float],
        selected_categories: List[Tuple]
    ) -> Dict[str, float]:
        """
        Apply category-level contextual weights to individual features.

        This method propagates the weights calculated at the category level
        down to individual features. Each feature inherits the weight of its
        parent category, which is then multiplied by the feature's base score.

        Args:
            feature_scores: Base similarity scores for features
            category_weights: Contextual weights for categories (from ContextualWeightCalculator)
            selected_categories: List of (category, similarity, features) for selected categories

        Returns:
            Dict[str, float]: Mapping from feature to final weighted score
        """
        # Build mapping from feature to its parent category
        feature_to_category = {}
        for category, _, features in selected_categories:
            for feature in features:
                feature_to_category[feature] = category

        weighted_features = {}

        print(f"\n⚖️ APPLYING WEIGHTS TO FEATURES:")
        for feature, base_score in feature_scores.items():
            # Get category for this feature (default to 'unknown' if not found)
            category = feature_to_category.get(feature, 'unknown')

            # Get category weight (default to 1.0 if not specified)
            weight = category_weights.get(category, 1.0)

            # Calculate final weighted score
            weighted_score = base_score * weight
            weighted_features[feature] = weighted_score

            print(f"   📍 {category}: {feature}")
            print(
                f"      base score: {base_score:.3f} × weight {weight:.2f} = {weighted_score:.3f}")

        return weighted_features

    def _populate_filters(
        self,
        filters: Dict[str, Any],
        all_positive_features: List,
        negative_features: List[str]
    ) -> None:
        """
        Populate the filters dictionary with extracted features for Elasticsearch.

        This method organizes features into three groups for Elasticsearch:
            - district_features_high_boost: Top 3 positive features (boost=5.0)
            - district_features_medium_boost: Next 3 positive features (boost=2.0)
            - district_features_negative: Features to exclude (must_not)

        The grouping is based on the assumption that higher-scoring features
        should receive higher boost multipliers in the search query.

        Args:
            filters: Filter dictionary to update (modified in-place)
            all_positive_features: List of (feature, score) for positive features
            negative_features: List of features to exclude
        """
        # ---------------------------------------------------------------------
        # Handle positive features (boosts)
        # ---------------------------------------------------------------------
        if all_positive_features:
            # Top 3 features get high boost (5.0) - highest relevance
            filters["district_features_high_boost"] = [
                feature for feature, _ in all_positive_features[:3]
            ]

            # Next 3 features get medium boost (2.0) - secondary relevance
            if len(all_positive_features) > 3:
                filters["district_features_medium_boost"] = [
                    feature for feature, _ in all_positive_features[3:6]
                ]

            print(
                f"🔴 HIGH BOOST features: {filters['district_features_high_boost']}")
            print(
                f"🟡 MEDIUM BOOST features: {filters.get('district_features_medium_boost', [])}")

        # ---------------------------------------------------------------------
        # Handle negative features (exclusions)
        # ---------------------------------------------------------------------
        if negative_features:
            # Limit to top 5 negative features to avoid over-blocking
            # Too many exclusions might result in zero results
            filters["district_features_negative"] = negative_features[:5]
            print(
                f"🔵 NEGATIVE (blocked) features: {filters['district_features_negative']}")
