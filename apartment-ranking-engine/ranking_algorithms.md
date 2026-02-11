# Apartment Ranking Approaches: From Cold-Start MCDM to Industry-Scale Hybrid Systems

## 📑 Contents

1. Classical Multi-Criteria Ranking of Apartment Listings (SAW, WPM, TOPSIS)  
   1.1 Overview  
   1.2 Behavioral Utility Normalization  
   1.3 Simple Additive Weighting (SAW)  
   1.4 Weighted Product Model (WPM)  
   1.5 TOPSIS (Utility-Based Variant)  
   1.6 Comparison Summary  
   1.7 Conclusion for MCDM Phase  

2. Machine Learning-Based Approaches for Apartment Ranking  
   2.1 Learn-to-Rank (LTR)  
   2.2 GBDT with Ranking Objectives  
   2.3 Neural Ranking Models  
   2.4 Key Insights Across ML-Based Approaches  

3. Other Practical Methods from Industry  
   3.1 Collaborative Filtering + Hybrid Ranking  
   3.2 Weighted Scoring Approaches  
   3.3 Feature Normalization and Benefit vs Cost Handling  
   3.4 Summary & Implications  


# 1. Classical Multi-Criteria Ranking of Apartment Listings (SAW, WPM, TOPSIS)

## 1.1 Overview

This research investigates multi-criteria decision making (MCDM) algorithms for ranking apartment listings under cold-start conditions, where no historical user interaction or booking data is available.  

The system ranks apartments based on explicit user preferences, expressed as:  
Target values (e.g., maximum price, minimum bedrooms),  
Relative weights (importance of each criterion),  
Intent types (ceiling, floor, or match).  

We evaluate and prototype three classical MCDM methods adapted for recommender systems:  

Simple Additive Weighting (SAW)  
Weighted Product Model (WPM)  
TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution)  

To bridge the gap between classical decision theory and modern recommendation needs, we introduce a behavioral, target-aware normalization layer that models user intent prior to aggregation.  

🎯 Problem Context & Cold-Start Constraint  

In standard recommender systems, ranking is often learned from:  

user clicks,  
bookings,  
ratings,  
or implicit feedback.  

However, in a cold-start scenario, none of these signals exist. Collaborative filtering and learning-to-rank models are therefore infeasible.  

Following industry practice in platforms such as Airbnb, Zillow, and Booking.com, cold-start ranking must rely on:  

content features,  
explicit preferences,  
deterministic and explainable scoring rules.  

MCDM methods are well-suited to this setting because they:  

require no training data,  
are transparent and interpretable,  
allow explicit user control.  


🧩 Apartment Representation & Criteria  

Each apartment listing is treated as an alternative $  A_i  $ evaluated across four criteria:

Criterion | Type | Description  
price | Cost | Monthly rent in EUR  
bedrooms | Benefit | Number of bedrooms  
area_m2 | Benefit | Apartment size in square meters  
floor_level | Benefit | Floor number  

Each criterion is associated with:  

a target value $  t_j  $,  
a weight $  w_j  $, where $  \sum w_j = 1  $,  
an intent describing how the target should be interpreted.  


🧠 User Intent Modeling  

Classical MCDM assumes monotonic preferences (“more is better” or “less is better”).  

Real users, however, reason in terms of constraints and ideals.  

We model this via three intent types:  

### Ceiling Intent  

“I want at most this value”  
(e.g., price ≤ 2000€)  

### Floor Intent  

“I want at least this value”  
(e.g., bedrooms ≥ 2)  

### Match Intent  

“I want something close to this value”  
(e.g., area ≈ 60 m²)  

This aligns with reference-point based decision theory and target-oriented MCDM  
(Keeney & Raiffa, 1976; Tversky & Kahneman, 1991).  


## 1.2 Behavioral Utility Normalization  

🔄 Behavioral Normalization (Pre-Aggregation)  

Before applying any MCDM algorithm, raw values are transformed into utility scores in [0,1], reflecting perceived user satisfaction.  

### Gaussian Utility Transformation  

For a value $  x  $, target $  t  $, and scale $  \sigma  $:  

$  u(x) = \exp\left(-\frac{(x - t)^2}{2\sigma^2}\right)  $  

This function:  

peaks at the target,  
smoothly penalizes deviation,  
is widely used in recommender systems and preference modeling.  


### Constraint Enforcement  

To respect hard user constraints:  

Ceiling: $  u(x) = 0  $ if $  x > t  $  
Floor: $  u(x) = 0  $ if $  x < t  $  

This hybrid approach combines:  

constraint satisfaction (Roy, 1996),  
smooth utility decay (Ricci et al., 2015).  

After this step, all criteria become benefit-oriented utilities.  


## 1.3 Simple Additive Weighting (SAW)

### Method Description  

SAW aggregates criteria using a weighted sum:  

$  S_i = \sum_{j=1}^{n} w_j \cdot u_{ij}  $  

Where:  

$  u_{ij}  $ is the normalized utility of apartment $  i  $ on criterion $  j  $,  
$  w_j  $ is the user-defined weight.  


### Properties  

Linear and compensatory  
Fully interpretable  
Deterministic and stable  


### Pros  

Simple and fast  
Easy to explain to users  
Widely used in housing decision support systems  


### Cons  

Assumes linear trade-offs  
Strong performance in one criterion can mask weakness in another  


### References  

Fishburn (1967)  
Hwang & Yoon (1981)  
Malczewski (1999)  


## 1.4 Weighted Product Model (WPM)

### Method Description  

WPM uses multiplicative aggregation:  

$  S_i = \prod_{j=1}^{n} (u_{ij})^{w_j}  $  

Equivalent to a weighted sum in log-space.  


### Interpretation  

Enforces conjunctive satisfaction  
Poor performance in any criterion sharply reduces the score  


### Pros  

Penalizes imbalance  
Suitable for “no-compromise” preferences  


### Cons  

Highly sensitive to normalization  
Requires all utilities to be strictly positive  
Less interpretable than SAW  


### Applicability Note  

Although WPM is traditionally defined for ratio-scale data, its use on normalized utility scores is supported in recommender-system literature when modeling strict preference satisfaction.  


### References  

Triantaphyllou (2000)  
Zavadskas et al. (2014)  
Ricci et al. (2015)  


## 1.5 TOPSIS (Utility-Based Variant)

### Classical TOPSIS  

TOPSIS ranks alternatives based on distance to:  

a positive ideal solution,  
a negative ideal solution.  


### Adaptation for This System  

Instead of raw criteria, TOPSIS is applied to utility space, resulting in a:  

Utility-Based TOPSIS  

This reflects perceived preference distances rather than raw numeric distances.  


### Steps  

Use behavioral utility matrix $  U  $  
Apply weights: $  V = U \cdot W  $  
Compute ideal and anti-ideal points  
Compute Euclidean distances  

Compute closeness coefficient:  

$  C_i = \frac{D_i^-}{D_i^+ + D_i^-}  $  


### Pros  

Balanced trade-off modeling  
Handles conflicting criteria well  
Produces normalized relevance scores  


### Cons  

Sensitive to weight selection  
Less transparent than SAW  


### References  

Hwang & Yoon (1981)  
Yu et al. (2018)  
Behzadian et al. (2012)  


## 1.6 Comparison Summary  

🔍 Ranking Stability & Disagreement Analysis  

To assess robustness, scores from SAW, WPM, and TOPSIS are compared.  

High variance across methods indicates:  

sensitivity to aggregation assumptions,  
uncertainty under cold-start conditions.  

Low variance indicates:  

stable, robust recommendations.  

This aligns with sensitivity analysis in MCDM.  


### References  

Saltelli et al. (2008)  
Triantaphyllou & Sánchez (1997)  


🧪 Algorithm Selection Guidelines  

User Preference Pattern | Recommended Method  
General ranking | SAW  
Strict constraints | WPM  
Balanced trade-offs | TOPSIS  
Production system | SAW + TOPSIS ensemble  


## 1.7 Conclusion for MCDM Phase  

🏁 Conclusion  

MCDM methods provide a principled, explainable foundation for apartment recommendation under cold-start conditions.  

By combining:  

behavioral utility modeling,  
explicit user preferences,  
classical aggregation methods,  

the system achieves:  

transparency,  
flexibility,  
and robustness without requiring historical data.  

This approach mirrors early-stage ranking strategies used by major real-estate and travel platforms and provides a strong baseline for future learning-based extensions.  


## 📚 References  

Keeney, R. L., & Raiffa, H. (1976). Decisions with Multiple Objectives. Wiley.  
Hwang, C. L., & Yoon, K. (1981). Multiple Attribute Decision Making. Springer.  
Roy, B. (1996). Multicriteria Methodology for Decision Aiding. Springer.  
Triantaphyllou, E. (2000). Multi-Criteria Decision Making Methods. Springer.  
Ricci, F., Rokach, L., & Shapira, B. (2015). Recommender Systems Handbook. Springer.  
Behzadian, M. et al. (2012). A comprehensive literature review of TOPSIS. Expert Systems with Applications.  
Saltelli, A. et al. (2008). Global Sensitivity Analysis. Wiley.  
Airbnb Engineering Blog (Search Ranking & Cold Start)  
Zillow Tech Blog (Property Ranking Systems)  

# 2. Machine Learning-Based Approaches for Apartment Ranking

This report covers Machine Learning-Based Approaches as specified in the project task (Section 2: Learn-to-Rank variants, GBDT with ranking objectives, Neural ranking models). It focuses on algorithm overview, real-world applications (companies/domains with specific examples and sources), feature handling (different scales like price vs. bedrooms), pros/cons, and implementation complexity/maintenance. Information is drawn from established literature and industry applications.

---

## 2.1 Learn-to-Rank (LTR) – Pointwise, Pairwise, Listwise

Overview: Learning-to-Rank (LTR) uses supervised ML to learn a ranking function from query-item relevance data (e.g., user clicks, bookings). It optimizes ranking metrics (NDCG, MAP) rather than just accuracy.

Pointwise: Treats ranking as independent regression/classification per item (predict relevance score).  

Pairwise: Compares pairs of items (e.g., RankNet, LambdaRank) – learns relative preference (A better than B).  

Listwise: Optimizes the entire ranked list (e.g., ListNet, SoftRank) – directly targets list-wise metrics.

### Real-World Examples/Domains:

Search engines: Google (BERT/RankBrain and transformer-based rankers), Bing (Microsoft – LambdaMART as core component), Yahoo (Yahoo! Learning to Rank Challenge, where LambdaMART variants won) Yahoo! Learning to Rank Challenge Overview.  

E-commerce: Amazon (product search ranking and recommendation systems) Amazon Science: From structured search to learning-to-rank-and-retrieve.  

Recommendations: Netflix (personalized content ranking), Spotify (playlist and discovery ranking), YouTube (video recommendation).  

Travel/Housing: Airbnb (search ranking for listings and experiences) Airbnb Engineering: Machine Learning-Powered Search Ranking of Airbnb Experiences.  

Advertising: Google Ads, Facebook/Meta Ads.  

Other: Wayfair (keyword search ranking), Zalando (catalog ranking).

### Feature Handling (different scales):

Normalization (min-max, z-score, or target-based) is essential for price (thousands) vs. bedrooms/area (single digits). Embeddings or feature transformations handle mixed numeric/text/geo data. All approaches benefit from scaling.

### Pros & Cons:

Pros (overall): Directly optimizes ranking metrics; handles user feedback (clicks/bookings). Pointwise is simplest. Pairwise/listwise better capture relative order.  

Cons: Pointwise ignores pairwise/listwise relationships (suboptimal NDCG). Pairwise scales poorly (O(n²) pairs). Listwise computationally expensive. Needs labeled ranking data.

### Implementation Complexity:

Pointwise: Very low (standard regression/classification – e.g., XGBoost/LightGBM regressor).  

Pairwise: Medium (pair sampling; LambdaRank variants).  

Listwise: High (full list optimization; harder training).

Maintenance: Low-medium (libraries like RankLib, LightGBM handle most). Scalable inference but data labeling is ongoing cost.

---

## 2.2 Gradient Boosted Decision Trees (GBDT) with Ranking Objectives

Overview: GBDT (e.g., LightGBM, XGBoost) trained with ranking losses/objectives. Most prominent is LambdaMART (MART trees + LambdaRank pairwise gradients) – approximates listwise objectives while optimizing NDCG/MAP directly via surrogate gradients (λ-gradients).

### Real-World Examples/Domains:

Web search: Microsoft Bing (core ranking component using LambdaMART) Microsoft Research on LambdaMART (references Yahoo Challenge win).  

E-commerce: Alibaba Taobao (product ranking), Wayfair (search ranking).  

Recommendations: Netflix (interleaving experiments with ranking models), Zalando (catalog ranking).  

Other: Manufacturing/supply chain (supplier evaluation), logistics (provider ranking balancing speed vs. risk).  

Historical benchmark: Yahoo! Learning to Rank Challenge (LambdaMART ensemble as winner) Yahoo! Learning to Rank Challenge Overview.

### Feature Handling (different scales):

GBDT is highly robust to mixed scales/raw features (no strict normalization needed). Handles tabular data (price, rooms, area, geo) + engineered features (distance, recency) exceptionally well. LambdaMART gradients focus on hard pairs regardless of scale.

### Pros & Cons:

Pros: Excellent performance on tabular/structured data; fast inference; interpretable (feature importance); strong baseline that often beats neural models on benchmarks; handles cost/benefit via loss design.  

Cons: Training pair computation intensive for large lists; less effective on unstructured text/images without feature engineering.

### Implementation Complexity:

Medium – Excellent libraries (LightGBM LGBMRanker, XGBoost rank:ndcg / LambdaMART). Training on GPU possible. Maintenance: Low (robust, few hyperparameters beyond v in VIKOR-like setups or pair sampling). Scalable for production (millions of candidates via multi-stage).

---

## 2.3 Neural Ranking Models

Overview: Deep neural networks for ranking (feed-forward, Two-Tower, cross-encoders, transformers/BERT-based like RankT5/ColBERT). Often used in multi-stage pipelines (retrieval → reranking). Can incorporate text (queries/descriptions), images, user history.

### Real-World Examples/Domains:

Search: Google Search (BERT/RankBrain and transformer rankers).  

Recommendations: Instagram Explore (Two-Tower NN), Netflix (multistage reranking), Spotify (recommendation ranking).  

E-commerce: Amazon (product search and news recommendation), Zalando (catalog ranking).  

Travel/Housing: Airbnb (deep learning for search ranking of listings/experiences) Airbnb turns to Deep Learning to Supercharge Their Search Rankings; Airbnb Engineering: Learning To Rank Diversely.  

Advertising: Meta/Facebook.  

Modern IR: ColBERT for efficient dense retrieval + ranking.

### Feature Handling (different scales):

Embeddings or learned representations naturally handle mixed scales (price normalized or binned, rooms/area embedded). Strong with unstructured data (listing text, photos). Requires careful preprocessing (scaling numeric features) or joint embedding.

### Pros & Cons:

Pros: Capture complex interactions (text, images, user behavior); end-to-end with LLMs; high accuracy on rich data; scalable reranking in multistage systems.  

Cons: Data-hungry (needs large labeled datasets); high compute (GPU/TPU); slower inference than GBDT; risk of overfitting.

### Implementation Complexity:

High – Frameworks: TensorFlow/PyTorch (Two-Tower, BERT fine-tuning), libraries like ColBERT, Hugging Face Transformers. Training expensive (data labeling, large models). Maintenance: High (model drift, retraining, serving costs). Best in multi-stage (use GBDT/hybrid first-stage + neural rerank).

---

## 2.4 Key Insights Across ML-Based Approaches

Hybrid Trend: Industry often combines (e.g., GBDT/LambdaMART for first-stage + neural/LLM reranking; classical MCDM weights + LTR).  

Scalability: Pointwise/GBDT easiest for tabular apartment data (price/rooms/area/location). Neural excels when adding text/photos/user history.  

For Apartment Ranking: Start with LambdaMART/GBDT (robust, interpretable, handles weights/scales well). Add neural for advanced personalization later. Needs user interaction data (clicks/views/bookings) for training.

---

# References

Yahoo! Learning to Rank Challenge Overview (Chapelle et al., 2011): https://proceedings.mlr.press/v14/chapelle11a/chapelle11a.pdf  

LambdaMART paper and extensions (Wu et al., Microsoft Research): http://www.cs.toronto.edu/~mvolkovs/www2011_lambdarank.pdf  

Airbnb Deep Learning for Search Ranking (2018): https://developer.nvidia.com/blog/airbnb-turns-to-deep-learning-to-supercharge-their-search-rankings  

Airbnb Engineering: Learning To Rank Diversely (2023): https://medium.com/airbnb-engineering/learning-to-rank-diversely-add6b1929621  

Airbnb Machine Learning-Powered Search Ranking of Experiences (2019): https://medium.com/airbnb-engineering/machine-learning-powered-search-ranking-of-airbnb-experiences-110b4b1a0789  

Amazon Science: From structured search to learning-to-rank-and-retrieve: https://www.amazon.science/blog/from-structured-search-to-learning-to-rank-and-retrieve  

Netflix Research: Lessons learnt from consolidating ML models in large-scale recommendation: https://research.netflix.com/publication/lessons-learnt-from-consolidating-ml-models-in-a-large-scale-recommendation  

General LTR surveys and applications: Various sources from Microsoft Research, Yahoo Challenges, and industry engineering blogs (e.g., Wayfair, Zalando, Spotify).

# 3. Other Methods from Industry

Real estate platforms treat apartment and home ranking as a multi-criteria decision-making problem. Users must balance benefits (e.g., number of bedrooms, amenities, location quality, school districts) against costs (e.g., price, commute time, HOA fees) while expecting results personalized to their past behavior.  

Because pure collaborative filtering struggles with sparse explicit feedback, cold-start issues, and rapidly changing inventory, leading platforms rely on hybrid ranking approaches. These combine collaborative signals (derived from user interactions) with content-based features (apartment attributes) and business rules to deliver scalable, relevant, and reasonably interpretable rankings.

---

## 3.1 Collaborative Filtering + Hybrid Ranking in Real Estate Platforms

Hybrid systems learn latent user preferences from implicit feedback (page views, dwell time, saves, inquiries) and integrate them with explicit multi-criteria attributes.

### Zillow’s Implicit Matrix Factorization (Hybrid Collaborative Filtering)

Zillow builds a user–item interaction matrix using implicit signals rather than explicit ratings, which are rare in real estate (Linda, 2018). Models are trained regionally (by geographic market) using Alternating Least Squares (ALS) on confidence-weighted interactions. Latent embeddings enable personalized ranking and “similar homes” discovery via nearest-neighbor search in embedding space. Collaborative outputs are combined downstream with content-based features (price, square footage, location) and operational rules to handle cold starts and business constraints.  

Self-Organizing Maps (SOMs) are used to visualize high-dimensional latent home vectors in 2D, revealing that geographic location and price are the strongest drivers of behavioral similarity.

**Pros**

Scales to millions of listings  
Captures behavioral similarity effectively  
Regional training reduces market noise  

**Cons**

Susceptible to data sparsity  
Latent representations require visualization tools for interpretability  

**Feature Handling**

Implicit confidence scores + downstream blending of heterogeneous attributes  

**Implementation Complexity**

Medium–high (regional model training + hybrid fusion layer)

---

### Airbnb’s Embedding-Based Retrieval (Two-Tower Neural Model)

Airbnb uses a two-tower neural architecture to project search queries and listings into a shared dense embedding space for efficient candidate retrieval before deeper ranking stages (Gao, 2025). The model is trained contrastively: the booked listing is treated as positive, while viewed-but-not-booked listings serve as negatives. Listing embeddings are pre-computed offline; query embeddings are computed in real time. Retrieval is performed using an Inverted File Index (IVF) approximate nearest neighbors (ANN) index, which balances speed, accuracy, and compatibility with dynamic filters and frequent inventory updates.

**Pros**

Handles flexible, intent-rich queries effectively  
Delivers significant improvements in booking conversion  
Scales to millions of listings with low latency  

**Cons**

Requires substantial offline compute for embedding updates  
Complex infrastructure (neural training + ANN serving)  

**Feature Handling**

Neural towers implicitly normalize and learn relationships across heterogeneous features (amenities, price, capacity, etc.)  

**Implementation Complexity**

High

---

### Realtor.com’s LightFM Hybrid Recommendations

Realtor.com employs the LightFM library to perform hybrid matrix factorization, generating personalized home recommendations based on user behavior and listing attributes (Realtor.com Engineering, 2020). User and item embeddings predict interaction likelihood. For cold-start users (limited or no history), the system falls back to content-based “similar homes” recommendations. Model performance is validated offline (precision/recall) and online (A/B tests showing lifts in click-through rate and lead-through rate).

**Pros**

Effectively mitigates cold-start problems  
Demonstrated measurable engagement improvements  
Leverages a mature, well-tested library  

**Cons**

Full personalization requires sufficient interaction history  

**Feature Handling**

Seamlessly integrates behavioral signals and explicit listing attributes  

**Implementation Complexity**

Medium

---

### Redfin Insights (Hybrid ML Scoring)

Redfin applies machine learning models that analyze 500+ attributes to produce features such as “Hot Homes” probability and Compete Score. Personalization is achieved through hybrid pipelines that blend user activity signals with content-based scoring, following patterns similar to those described above.

---

## 3.2 Weighted Scoring Approaches (Zillow, Realtor.com, Redfin, etc.)

Explicit weighted-sum or Simple Additive Weighting (SAW) methods are rarely used as the primary ranking mechanism in large-scale consumer platforms due to challenges in personalization, scalability, and optimal weight discovery. Instead, weighted scoring appears in:

Downstream hybrid fusion layers (rule-based or learned weights on normalized content features)  
User-facing filter/sort tools (implicit weighting via price range, bedroom count, etc.)  
Auxiliary or explainability scorings (e.g., price per square foot, commute-adjusted affordability)  

**Pros**

Highly interpretable  
Easy to implement, debug, and explain to stakeholders  

**Cons**

Difficult to manually tune weights at scale  
Cannot easily capture feature interactions or non-linear trade-offs  

**Real-World Usage**

Most commonly blended into downstream stages of machine learning pipelines (e.g., Zillow’s rule-based post-processing).

---

## 3.3 Feature Normalization and Benefit vs. Cost Handling

Multi-criteria apartment features exist on vastly different scales (price in dollars, bedrooms as integers, commute time in minutes, ratings as stars). Normalization is essential for fair comparison:

Numerical features: Min-max scaling, z-score standardization, logarithmic transformation (especially useful for right-skewed attributes like price)  

Categorical features: One-hot encoding or learned embeddings  

Benefit vs. cost trade-offs: Modern neural/embedding models learn implicit utility functions (e.g., high price is penalized unless offset by superior location, size, or amenities). Explicit approaches may apply negative weighting to cost features or compute separate benefit and cost sub-scores.

**Pros**

Enables apples-to-apples comparison across criteria  
Critical for any meaningful multi-criteria weighting  

**Cons**

Poor choice of normalization method can distort relative feature importance  

**Industry Practice**

Standard in hybrid and neural-based systems (e.g., Airbnb’s two-tower encoding, Realtor.com’s LightFM embeddings, Zillow’s downstream feature blending).

---

## 3.4 Summary & Implications for Apartment Ranking Engine

Industry leaders have converged on hybrid machine learning approaches — combining collaborative filtering (behavioral signals) with content-based features (explicit apartment attributes) — as the most effective way to deliver personalized, scalable, and maintainable multi-criteria ranking in real estate.  

For the apartment ranking engine prototype phase, hybrid methods offer the strongest balance of personalization, performance, and interpretability.

---

# References

Gao, H. (2025, March 19). Embedding-based retrieval for Airbnb search. Airbnb Tech Blog. https://airbnb.tech/uncategorized/embedding-based-retrieval-for-airbnb-search/  

Linda, O. (2018, June 12). Visualizing matrix factorization using self-organizing maps. Zillow Tech Hub. https://www.zillow.com/tech/visualizing-matrix-factorization/  

Realtor.com Engineering. (2020, December 2). Personalized recommended homes. realtor.com Tech Blog. https://techblog.realtor.com/personalized-recommended-homes/  
