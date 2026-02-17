"""
Semantic feature matching for district-level features.
"""
import re
from typing import Dict, Any, List, Optional, Tuple

import numpy as np

from ..embedding_service import EmbeddingService


class SmartRuleApplier:
    """
    Applies smart rules for feature incompatibilities based on category confidence and context.

    These rules prevent incompatible feature combinations by automatically
    blocking features that conflict with the user's apparent intent.
    Rules are applied only when confidence is high to avoid false positives.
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
        # Context detection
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

        # Rule application
        for category, score in selected_categories_with_scores:
            # RULE 1: Safety context → block nightlife
            if category == 'safety':
                if score >= self.SAFETY_HIGH_CONFIDENCE or has_safety_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(safety confidence: {score:.3f}"
                          f"{' + explicit context' if has_safety_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in self.NIGHTLIFE_FEATURES:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)
                            print(f"      ⛔ Blocked: {feature}")

            # RULE 2: Family-friendly context → block nightlife
            elif category == 'family_friendly':
                if score >= self.FAMILY_HIGH_CONFIDENCE or has_family_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(family confidence: {score:.3f}"
                          f"{' + explicit context' if has_family_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in self.NIGHTLIFE_FEATURES:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)
                            print(f"      ⛔ Blocked: {feature}")

            # RULE 3: Elderly-friendly context → block nightlife
            elif category == 'elderly_friendly':
                if score >= self.ELDERLY_HIGH_CONFIDENCE or has_elderly_context:
                    print(f"   🚫 SMART RULE: Blocking nightlife "
                          f"(elderly confidence: {score:.3f}"
                          f"{' + explicit context' if has_elderly_context else ''})")

                    if 'district_features_negative' not in filters:
                        filters['district_features_negative'] = []

                    for feature in self.NIGHTLIFE_FEATURES:
                        if feature not in filters['district_features_negative']:
                            filters['district_features_negative'].append(
                                feature)
                            if feature not in negative_features:
                                negative_features.append(feature)
                            print(f"      ⛔ Blocked: {feature}")

        # Summary
        if filters.get('district_features_negative'):
            print(f"\n   📊 SMART RULES RESULT: {len(filters['district_features_negative'])} "
                  f"negative features total")


class FeatureMatcher:
    """
    Performs semantic matching of district-level features from natural language queries.

    Features:
        - Query phrase extraction
        - Category-level matching
        - Feature extraction with polarity classification
        - Smart incompatibility rules

    The extracted features are stored in the filters dictionary for later use in
    Elasticsearch queries (high/medium boost for positives, must_not for negatives).
    """

    def __init__(
        self,
        embedder: EmbeddingService,
        feature_to_embedding: Dict[str, np.ndarray],
        feature_polarity: Dict[str, str],
        feature_categories: Dict[str, Any],
        category_embeddings: Dict[str, np.ndarray],
        cosine_similarity_func
    ):
        """
        Initialize the FeatureMatcher.

        Args:
            embedder: EmbeddingService instance
            feature_to_embedding: Precomputed feature embeddings
            feature_polarity: Polarity mapping for features
            feature_categories: Feature categories data
            category_embeddings: Precomputed category embeddings
            cosine_similarity_func: Function to compute cosine similarity
        """
        self.embedder = embedder
        self.feature_to_embedding = feature_to_embedding
        self.FEATURE_POLARITY = feature_polarity
        self.feature_categories = feature_categories
        self.category_embeddings = category_embeddings
        self.cosine_similarity = cosine_similarity_func
        self.smart_rule_applier = SmartRuleApplier()

        # Constants for query processing
        self.FILTER_WORDS = {
            'zimmer', 'room', 'bedroom', 'apartment', 'wohnung', 'flat',
            'studio', 'loft', 'haus', 'house', 'maisonette', 'penthouse', 'bungalow',
            'bis', 'under', 'eur', 'euro',
            'good', 'guter', 'gute', 'great',
            'i', 'want', 'need', 'looking', 'for', 'ich', 'brauche', 'suche',
            'a', 'an', 'the', 'der', 'die', 'das', 'ein', 'eine',
            'my', 'mein', 'meine', 'our', 'unser',
        }

        self.POSITIVE_INTENT_KEYWORDS = [
            "with", "has", "good", "great", "excellent", "and", "und", "near",
            "close to", "nahe", "nearby", "nice", "want", "need", "mit"
        ]

        self.NEGATIVE_INTENT_KEYWORDS = [
            "without", "no", "not", "avoid", "bad", "poor", "lack", "ohne",
            "kein", "nicht"
        ]

        self.NIGHTLIFE_KEYWORDS = [
            "nightlife", "nachtleben", "bars", "clubs", "party", "ausgehen",
            "evening", "late", "venues", "abend"
        ]

        # Thresholds
        self.FEATURE_RELEVANCE_THRESHOLD = 0.35
        self.DIRECT_MATCH_THRESHOLD = 0.5

    def is_feature_relevant_query(self, query: str) -> Tuple[bool, float]:
        """
        Dynamically detect if a query is feature-related using semantic understanding.

        This method determines whether a user query should trigger feature-based
        matching or if it's purely about structural filters (price, rooms, etc.).
        The approach combines heuristic rules with semantic similarity to avoid
        hard-coded keyword lists while maintaining high accuracy.

        Args:
            query: The raw user query string

        Returns:
            Tuple[bool, float]: (is_relevant, confidence_score)
                - is_relevant: True if query appears to request specific features
                - confidence_score: Similarity score to best matching category (0.0-1.0)
        """
        query_lower = query.lower()
        words = query_lower.split()

        # 1️⃣ HEURISTIC EXCLUSION: Filter-only queries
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

        # 2️⃣ EXPLICIT INTENT DETECTION: High-confidence feature indicators
        explicit_intent_indicators = self.POSITIVE_INTENT_KEYWORDS + \
            self.NEGATIVE_INTENT_KEYWORDS
        has_explicit_indicator = any(
            indicator in query_lower for indicator in explicit_intent_indicators
        )

        if has_explicit_indicator:
            print(f"✓ Explicit feature intent detected - activating feature matching")
            return True, 1.0

        # 3️⃣ SEMANTIC ANALYSIS: Compare query against feature categories
        query_embedding = self.embedder.embed_text(query)

        max_category_similarity = 0.0
        best_matching_category = None

        for category, category_embedding in self.category_embeddings.items():
            similarity = self.cosine_similarity(
                query_embedding, category_embedding)
            if similarity > max_category_similarity:
                max_category_similarity = similarity
                best_matching_category = category

        # 4️⃣ THRESHOLD-BASED DECISION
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
        max_categories: int = 2,
        max_features_per_category: int = 2,
    ) -> Dict[str, Any]:
        """
        Perform dynamic semantic matching of district-level features from natural language queries.

        This method analyzes user queries to extract relevant district features by:
        1. Breaking the query into meaningful phrases
        2. Matching phrases against pre-defined feature categories using embeddings
        3. Aggregating category scores across phrases
        4. Selecting top categories based on similarity thresholds
        5. Extracting positive and negative features
        6. Applying smart rules for feature incompatibilities

        Args:
            query: Raw user query string (e.g., "quiet apartment near park with good transport")
            filters: Filter dictionary to populate with extracted features
            category_threshold: Minimum similarity score for category selection (default: 0.40)
            max_categories: Maximum number of categories to consider (default: 2)
            max_features_per_category: Maximum features to extract per category (default: 2)

        Returns:
            Updated filters dictionary with keys:
                - district_features_high_boost: Top positive features (boost=5.0)
                - district_features_medium_boost: Secondary positive features (boost=2.0)
                - district_features_negative: Features to exclude (must_not)
        """
        # Early exit conditions
        if not self.feature_to_embedding:
            print("⚠️ No feature embeddings available")
            return filters

        is_relevant, _ = self.is_feature_relevant_query(query)
        if not is_relevant:
            print("⚠️ Query not feature-relevant")
            return filters

        # Detect intent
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
            return filters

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
            return filters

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
            return filters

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
            negative_features = self._auto_block_negatives(
                selected_categories, negative_features
            )

        # =========================================================================
        # STEP 8: APPLY SMART INCOMPATIBILITY RULES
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
        # STEP 9: POPULATE FILTERS FOR ELASTICSEARCH
        # =========================================================================
        self._populate_filters(
            filters, all_positive_features, negative_features)

        return filters

    def _extract_meaningful_phrases(self, query_lower: str) -> List[str]:
        """Extract meaningful phrases from the query."""
        phrases = []
        separators = r'[,]|\s+und\s+|\s+and\s+|\s+with\s+|\s+mit\s+'
        raw_phrases = re.split(separators, query_lower)

        for raw_phrase in raw_phrases:
            phrase = raw_phrase.strip()
            phrase_words = []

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
        """Rank categories for each extracted phrase."""
        phrase_category_scores = {}

        for phrase in phrases:
            phrase_embedding = self.embedder.embed_text(phrase)
            phrase_scores = []

            for category, category_embedding in self.category_embeddings.items():
                similarity = self.cosine_similarity(
                    phrase_embedding, category_embedding)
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
        """Aggregate category scores across phrases using max pooling."""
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
        """Select top categories above threshold with intent-based adjustment."""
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
        max_features_per_category: int
    ) -> Dict[str, float]:
        """Extract features from selected categories and add direct matches."""
        feature_scores = {}

        # Add features from selected categories (using category similarity)
        for category, category_similarity, features in selected_categories:
            for feature in features[:max_features_per_category]:
                feature_scores[feature] = category_similarity

        # Add direct feature matches (high similarity to query)
        for feature, feature_embedding in self.feature_to_embedding.items():
            direct_similarity = self.cosine_similarity(
                query_emb, feature_embedding)

            if direct_similarity >= self.DIRECT_MATCH_THRESHOLD:
                feature_scores[feature] = max(
                    feature_scores.get(feature, 0),
                    direct_similarity
                )
                print(
                    f"  ⭐ Direct feature match: {feature} (similarity: {direct_similarity:.3f})")

        return feature_scores

    def _classify_features(
        self,
        feature_scores: Dict[str, float],
        user_wants_negative: bool
    ) -> Tuple[List, List]:
        """Classify features as positive or negative based on intent."""
        sorted_features = sorted(
            feature_scores.items(), key=lambda x: x[1], reverse=True)

        all_positive_features = []
        negative_features = []

        if user_wants_negative:
            # Negative intent: block all matched features
            print("🔴 NEGATIVE INTENT DETECTED - blocking all matched features")
            for feature, _ in sorted_features:
                negative_features.append(feature)
        else:
            # Normal/positive intent: separate by polarity
            for feature, score in sorted_features:
                polarity = self.FEATURE_POLARITY.get(feature, "positive")

                if polarity == "negative":
                    negative_features.append(feature)
                else:
                    all_positive_features.append((feature, score))

        return all_positive_features, negative_features

    def _auto_block_negatives(
        self,
        selected_categories: List[Tuple],
        negative_features: List[str]
    ) -> List[str]:
        """Automatically block negative features from same categories."""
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

        return negative_features

    def _populate_filters(
        self,
        filters: Dict[str, Any],
        all_positive_features: List,
        negative_features: List[str]
    ) -> None:
        """Populate filters dictionary with extracted features."""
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
