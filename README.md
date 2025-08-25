# layered-recommender-system-da
Building a recommender system that suggests districts to users based on their preferences and behavior.

# Rough Plan

## Phase 1: Data Understanding & Strategy

- **Study data we have / identify gaps**
  - Catalog available datasets (district-level data such as demographics, housing, amenities, safety, culture, transport).
  - Identify missing features that are critical for recommendations (e.g., green spaces, affordability, cultural density).
  - Propose external data sources (e.g., OpenStreetMap, Berlin Open Data, real estate listings, event APIs).

- **Research recommender systems / draft plan**
  - Review existing approaches for recommender
  - Evaluate feasibility given available data (e.g., no user history → focus on content-based + experimental).
  - Draft system architecture: how data flows from user input → algorithm → ranked district output (or at least discuss it? In the beginning should be very simple)

- **Compare across the dev data we have**
  - Run exploratory analysis to see how districts differ (mean/variance of key features).
  - Identify correlations between features and potential user preferences (e.g., affordability vs. nightlife density).
  - Benchmark: create a simple baseline recommender (rule-based) to compare against advanced models later.

---

## Phase 2: Exploratory Analysis & District Representation

- **Clustering & Dimensionality Reduction**
  - Apply PCA, t-SNE, UMAP to represent districts in lower-dimensional space.
  - Cluster districts (k-means, DBSCAN, hierarchical) to group similar neighborhoods. ( Collaborate with Cluster Team)

- **Correlation Analysis**
  - Examine correlations between district features (e.g., high nightlife → higher rent, more green areas → family-friendly).
  - Build feature importance insights to guide which inputs should weigh more in the recommendation system.
  - Visualize correlations (heatmaps, pairwise scatter plots) to support model design.

---

## Phase 3: Recommendation Engine

### Preference Matching Algorithm
- **Translate user preferences into feature weights**
  - For each user input (e.g., “affordability,” “nightlife,” “family-friendly”), map it to measurable district features.
  - Normalize features (e.g., rent index scaled 0–1, nightlife venues per 1k residents).
  - Assign weights based on user preference intensity (slider, ranking, or binary toggle).

- **Compute similarity scores**
  - Represent each district as a feature vector.
  - Represent user preferences as a weighted feature vector.
  - Compute similarity using cosine similarity or Euclidean distance.

- **Explore hybrid models**
  - Blend preference matching with popularity/engagement metrics (e.g., similarity score + popularity index).
  - Test weighted combination formulas.

---

### Ranking & Scoring System
- **Define scoring function**
  - Weighted sum of feature scores (based on user preferences).
  - Cosine similarity between user preference vector and district vector.

- **Experiment with ranking approaches**
  - Pure similarity-based ranking.
  - Similarity + cluster proximity ranking (recommend districts from the closest cluster).
  - Hybrid approach (similarity + popularity + diversity to avoid repetitive recommendations).

- **Evaluate & refine**
  - Use simulated profiles (e.g., “student seeking affordability + nightlife” or “family with kids wanting green space + safety”) to test recommendations.
  - Adjust weighting logic and scoring formula based on qualitative feedback.

---

## Deliverables after Phase 3
- A baseline recommender (content-based filtering).
- A clustering-based enhancement for grouping districts.
- An experimental ranking system with scoring function variants.
- Documentation of evaluation results with sample recommendations.

