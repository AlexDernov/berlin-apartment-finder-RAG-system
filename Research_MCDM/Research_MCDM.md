
# 🏙️ Berlin District Recommender System 
## Research on Multi-Criteria Decision Making (MCDM) Methods

## 📌 Overview

This project explores **multi-criteria decision-making (MCDM) methods** for ranking **Berlin districts** based on real estate listings and user-defined preferences.  

We analyze three well-established approaches:

1. [TOPSIS (Technique for Order of Preference by Similarity to Ideal Solution)](#1️⃣-topsis--comprehensive-methodology)
2. [PROMETHEE II (Preference Ranking Organization Method for Enrichment Evaluations)](#2️⃣-promethee-ii---preference-ranking-organization-method-for-enrichment-evaluation)
3. [AHP (Analytic Hierarchy Process)](#3️⃣-ahp--analytic-hierarchy-process)
 

Each method offers unique strengths, and together they provide a **robust recommender system** for district selection.

---

## 1️⃣ TOPSIS — Comprehensive Methodology

## Table of Contents
1. [Introduction and Theoretical Background](#1-introduction-and-theoretical-background)
2. [Mathematical Formulation](#2-mathematical-formulation)
3. [Algorithm Steps](#3-algorithm-steps)
4. [Implementation Considerations](#4-implementation-considerations)
5. [Real Estate Applications](#5-real-estate-applications)
6. [Academic References and Recent Research](#6-academic-references-and-recent-research)
7. [Best Practices for Apartment District Scoring](#7-best-practices-for-apartment-district-scoring)
8. [Implementation Guidance](#8-implementation-guidance)

## 1. Introduction and Theoretical Background

### What is TOPSIS?

The Technique for Order of Preference by Similarity to Ideal Solution (TOPSIS) is a multi-criteria decision analysis (MCDA) method originally developed by Ching-Lai Hwang and Yoon in 1981, with further refinements by Yoon in 1987, and Hwang, Lai, and Liu in 1993.

TOPSIS is fundamentally based on the concept that the optimal alternative should have:
- **Shortest geometric distance** from the **Positive Ideal Solution (PIS)**
- **Longest geometric distance** from the **Negative Ideal Solution (NIS)**

### Why TOPSIS Matters for Real Estate

In real estate location selection, decision-makers face multiple conflicting criteria such as price, accessibility, amenities, safety, and proximity to facilities. TOPSIS provides a structured approach to evaluate these complex trade-offs systematically.

### Core Principles

1. **Compensatory Method**: Poor performance in one criterion can be offset by excellent performance in another
2. **Multi-criteria Evaluation**: Handles multiple conflicting objectives simultaneously
3. **Quantitative Ranking**: Provides numerical scores for objective comparison
4. **Flexible Weighting**: Accommodates different priority levels for various criteria

## 2. Mathematical Formulation

### Decision Matrix Structure

Given m alternatives (A₁, A₂, ..., Aₘ) and n criteria (C₁, C₂, ..., Cₙ), the decision matrix X is represented as:

```
X = [x_ij]_{m×n}
```

Where x_ij represents the performance value of alternative i with respect to criterion j.

### Key Mathematical Components

#### 2.1 Normalization Formula

**Vector Normalization (Euclidean Distance)**:
```
r_ij = x_ij / √(∑_{k=1}^{m} x_{kj}²)
```

**Linear Normalization (Min-Max)**:
```
r_ij = (x_ij - min_j) / (max_j - min_j)  [for benefit criteria]
r_ij = (max_j - x_ij) / (max_j - min_j)  [for cost criteria]
```

#### 2.2 Weighted Normalized Matrix

```
t_ij = r_ij × w_j
```

Where w_j is the weight of criterion j, and ∑w_j = 1.

#### 2.3 Ideal Solutions

**Positive Ideal Solution (A⁺)**:
```
A⁺ = {t₁⁺, t₂⁺, ..., t_n⁺}
```

Where:
- t_j⁺ = max_i(t_ij) for benefit criteria
- t_j⁺ = min_i(t_ij) for cost criteria

**Negative Ideal Solution (A⁻)**:
```
A⁻ = {t₁⁻, t₂⁻, ..., t_n⁻}
```

Where:
- t_j⁻ = min_i(t_ij) for benefit criteria
- t_j⁻ = max_i(t_ij) for cost criteria

#### 2.4 Distance Calculations

**Distance from Positive Ideal Solution**:
```
D_i⁺ = √(∑_{j=1}^{n} (t_ij - t_j⁺)²)
```

**Distance from Negative Ideal Solution**:
```
D_i⁻ = √(∑_{j=1}^{n} (t_ij - t_j⁻)²)
```

#### 2.5 Relative Closeness Index

```
C_i = D_i⁻ / (D_i⁺ + D_i⁻)
```

Where 0 ≤ C_i ≤ 1. Higher values indicate better alternatives.

## 3. Algorithm Steps

### Step 1: Decision Matrix Construction
- Define alternatives (districts/locations)
- Identify evaluation criteria
- Collect performance data for each alternative-criterion pair

### Step 2: Matrix Normalization
- Apply normalization technique to eliminate scale differences
- Choose between vector normalization or linear normalization based on data characteristics

### Step 3: Weight Assignment
- Determine criterion weights based on stakeholder preferences
- Ensure weights sum to 1.0
- Consider using priority levels (1-3) for systematic weight assignment

### Step 4: Weighted Normalized Matrix Calculation
- Multiply normalized values by corresponding criterion weights
- Create weighted normalized decision matrix

### Step 5: Ideal Solutions Identification
- Determine positive ideal solution (best values for each criterion)
- Determine negative ideal solution (worst values for each criterion)
- Consider benefit vs. cost nature of each criterion

### Step 6: Distance Calculations
- Calculate Euclidean distances from each alternative to ideal solutions
- Compute both positive and negative distances

### Step 7: Relative Closeness Calculation
- Calculate relative closeness index for each alternative
- Values range from 0 to 1, with higher values indicating better performance

### Step 8: Ranking and Selection
- Rank alternatives based on relative closeness values
- Select top-performing alternatives for further consideration

## 4. Implementation Considerations

### 4.1 Normalization Techniques

**Vector Normalization**:
- **Pros**: Preserves relative relationships, stable results
- **Cons**: Sensitive to extreme values
- **Best for**: Data with normal distribution, no extreme outliers

**Linear Normalization (Min-Max)**:
- **Pros**: Bounded results [0,1], intuitive interpretation
- **Cons**: Sensitive to outliers, affected by range
- **Best for**: Data with known acceptable ranges

### 4.2 Weight Assignment Strategies

#### Priority-Based Weighting
For user requests with priority levels 1-3:
```python
priority_weights = {
    1: 0.5,   # High priority
    2: 0.3,   # Medium priority  
    3: 0.2    # Low priority
}
```

#### Analytical Hierarchy Process (AHP) Integration
- Use AHP for systematic weight derivation
- Ensure consistency in pairwise comparisons
- Validate weights with stakeholders

### 4.3 Criteria Classification

**Benefit Criteria** (higher values are better):
- Number of amenities (parks, pools, schools)
- Safety scores
- Proximity to facilities (measured as accessibility index)

**Cost Criteria** (lower values are better):
- Price per square meter
- Distance to facilities (measured in kilometers)
- Noise levels
- Crime rates

## 5. Real Estate Applications

### 5.1 Apartment District Scoring Use Case

**Typical Criteria for District Evaluation**:

1. **Economic Factors**:
   - Average rent prices
   - Property appreciation rates
   - Cost of living index
   - Tax rates

2. **Infrastructure and Accessibility**:
   - Public transportation availability
   - Road connectivity
   - Internet and utility services
   - Parking availability

3. **Amenities and Services**:
   - Number of parks and recreational facilities
   - Educational institutions (schools, universities)
   - Healthcare facilities
   - Shopping centers and restaurants

4. **Safety and Environment**:
   - Crime statistics
   - Environmental quality (air, noise pollution)
   - Emergency services response time
   - Neighborhood safety index

5. **Social and Cultural Factors**:
   - Community demographics
   - Cultural attractions
   - Social infrastructure
   - Quality of life indicators

### 5.2 Recent Applications (2024-2025)

#### Spherical Fuzzy TOPSIS for Apartment Provider Evaluation
- **Study**: Vietnam apartment market evaluation using SF-TOPSIS
- **Key Innovation**: Integration with Spherical Fuzzy Sets to handle uncertainty
- **Validation**: Correlation coefficients above 0.7778 for method reliability
- **Critical Finding**: Legal aspects identified as crucial factor in apartment selection

#### Transit Warehouse Location Selection
- **Study**: Turkey disaster logistics case study (December 2024)
- **Method**: IF AHP-TOPSIS integration
- **Application**: Optimal location determination for disaster logistics warehouses
- **Innovation**: Intuitionistic Fuzzy sets for handling imprecise data

#### E-commerce Hub Location Selection
- **Study**: Online grocery distribution (May 2025)
- **Method**: Hybrid AHP and Spherical Fuzzy TOPSIS
- **Focus**: Delivery hub location optimization
- **Contribution**: Advanced fuzzy logic integration

## 6. Academic References and Recent Research

### Foundational Papers

1. **Hwang, C. L., & Yoon, K. (1981)**. *Multiple Attribute Decision Making: Methods and Applications*. Springer-Verlag, New York.

2. **Yoon, K. (1987)**. A reconciliation among discrete compromise solutions. *Journal of the Operational Research Society*, 38(3), 277-286.

3. **Hwang, C. L., Lai, Y. J., & Liu, T. Y. (1993)**. A new approach for multiple objective decision making. *Computers & Operations Research*, 20(8), 889-899.

### Recent Research (2024-2025)

#### 2024 Publications

1. **Yesilcayir, S., et al. (December 2024)**. *Transit warehouse location selection by IF AHP-TOPSIS integrated methods for disaster logistics: A case study of Turkey*. Research on disaster logistics applications of TOPSIS methodology.

2. **MDPI Symmetry Journal (December 2024)**. *A Novel TOPSIS Framework for Multi-Criteria Decision Making with Random Hypergraphs: Enhancing Decision Processes*. Novel framework combining TOPSIS with random hypergraphs for improved decision-making processes.

3. **Madanchian, M., & Taherdoost, H. (2023)**. *A comprehensive guide to the TOPSIS method for multi-criteria decision making*. SSRN Electronic Journal. Comprehensive methodology review and applications.

#### 2025 Publications

1. **MDPI Processes Journal (May 2025)**. *A Sustainable Multi-Criteria Decision-Making Framework for Online Grocery Distribution Hub Location Selection*. Advanced application of hybrid AHP-SFTOPSIS methodology.

2. **PubMed (December 2023, ongoing applications)**. *Streamlining apartment provider evaluation: A spherical fuzzy multi-criteria decision-making model*. Two-stage SF-Delphi and SF-TOPSIS approach for apartment provider evaluation in Vietnam.

### Key Research Trends (2024-2025)

1. **Fuzzy Logic Integration**: Advanced fuzzy sets (spherical, intuitionistic) for handling uncertainty
2. **Hybrid Methodologies**: Combination with AHP, Delphi, and other MCDA methods
3. **Dynamic Weight Calculation**: Automatic weight derivation based on data characteristics
4. **Hypergraph Applications**: Novel framework using random hypergraphs for criteria interactions
5. **Real Estate Focus**: Increased application to housing, location selection, and urban planning

## 7. Best Practices for Apartment District Scoring

### 7.1 Data Collection and Preparation

#### Essential Data Requirements
```python
required_data = {
    'district_id': 'Unique identifier for each district',
    'price_euro': 'Average price per square meter',
    'number_of_rooms': 'Average room count',
    'amenities_count': {
        'parks': 'Number of parks within 1km radius',
        'schools': 'Number of schools within 2km radius', 
        'pools': 'Number of swimming facilities',
        'shopping_centers': 'Number of major shopping areas'
    },
    'distances': {
        'city_center': 'Distance to city center (km)',
        'public_transport': 'Distance to nearest station (km)',
        'hospital': 'Distance to nearest hospital (km)'
    },
    'safety_score': 'Normalized safety index [0-100]',
    'environmental_quality': 'Air/noise quality index'
}
```

#### Data Quality Assurance
1. **Missing Value Treatment**: Use interpolation or district-average imputation
2. **Outlier Detection**: Apply statistical methods to identify anomalies
3. **Data Standardization**: Ensure consistent units and scales
4. **Temporal Consistency**: Use data from same time period

### 7.2 Criteria Classification Guidelines

#### Benefit Criteria (Higher = Better)
- Safety scores
- Number of amenities
- Environmental quality index
- Public transportation accessibility
- Educational facility ratings

#### Cost Criteria (Lower = Better)
- Price per square meter
- Distance to key facilities
- Noise pollution levels
- Crime rates
- Commute time to business districts

### 7.3 Weight Assignment Strategies

#### Priority-Level Mapping
```python
def calculate_priority_weights(user_preferences):
    """
    Convert user priority levels to normalized weights
    Priority levels: 1 (High), 2 (Medium), 3 (Low)
    """
    priority_map = {1: 3, 2: 2, 3: 1}  # Inverse mapping
    total_weight = sum(priority_map[p] for p in user_preferences.values())
    
    normalized_weights = {}
    for criterion, priority in user_preferences.items():
        normalized_weights[criterion] = priority_map[priority] / total_weight
    
    return normalized_weights
```

#### Dynamic Weight Adjustment
- **Stakeholder Input**: Regular consultation with end-users
- **Performance Feedback**: Adjust weights based on selection outcomes
- **Market Conditions**: Modify weights for changing market priorities

### 7.4 Implementation Workflow

#### Phase 1: Setup and Data Preparation
1. Define evaluation criteria
2. Collect and validate data
3. Classify criteria as benefit/cost
4. Handle missing values and outliers

#### Phase 2: User Preference Integration
1. Capture user requirements and priorities
2. Convert priorities to numerical weights
3. Validate weight assignments
4. Document decision rationale

#### Phase 3: TOPSIS Execution
1. Construct decision matrix
2. Apply appropriate normalization
3. Calculate weighted normalized matrix
4. Determine ideal solutions
5. Compute distances and rankings

#### Phase 4: Results Analysis and Validation
1. Sensitivity analysis for weight variations
2. Robustness testing with different normalization methods
3. Stakeholder validation of results
4. Documentation of recommendations

## 8. Implementation Guidance

### 8.1 Handling Mixed Criteria Types

#### Systematic Approach
```python
def classify_criteria(criteria_dict):
    """
    Classify criteria as benefit or cost based on nature
    """
    benefit_criteria = [
        'safety_score', 'amenities_count', 'environmental_quality',
        'public_transport_accessibility', 'school_ratings'
    ]
    
    cost_criteria = [
        'price_euro', 'distance_to_center', 'distance_to_hospital',
        'noise_level', 'crime_rate', 'commute_time'
    ]
    
    classification = {}
    for criterion in criteria_dict:
        if criterion in benefit_criteria:
            classification[criterion] = 'benefit'
        elif criterion in cost_criteria:
            classification[criterion] = 'cost'
        else:
            # Default classification or user input required
            classification[criterion] = 'benefit'  # Safe default
    
    return classification
```

### 8.2 Normalization Implementation

#### Vector Normalization
```python
import numpy as np

def vector_normalize(matrix):
    """
    Apply vector normalization to decision matrix
    """
    normalized_matrix = np.zeros_like(matrix)
    for j in range(matrix.shape[1]):
        column_norm = np.sqrt(np.sum(matrix[:, j] ** 2))
        normalized_matrix[:, j] = matrix[:, j] / column_norm
    return normalized_matrix
```

#### Min-Max Normalization
```python
def minmax_normalize(matrix, criteria_types):
    """
    Apply min-max normalization considering benefit/cost criteria
    """
    normalized_matrix = np.zeros_like(matrix)
    
    for j in range(matrix.shape[1]):
        col_min = np.min(matrix[:, j])
        col_max = np.max(matrix[:, j])
        
        if criteria_types[j] == 'benefit':
            # For benefit criteria: higher values are better
            normalized_matrix[:, j] = (matrix[:, j] - col_min) / (col_max - col_min)
        else:
            # For cost criteria: lower values are better
            normalized_matrix[:, j] = (col_max - matrix[:, j]) / (col_max - col_min)
    
    return normalized_matrix
```

### 8.3 Distance Calculations and Ranking

#### Complete TOPSIS Implementation
```python
def topsis_algorithm(decision_matrix, weights, criteria_types):
    """
    Complete TOPSIS algorithm implementation
    """
    # Step 1: Normalize decision matrix
    normalized_matrix = minmax_normalize(decision_matrix, criteria_types)
    
    # Step 2: Apply weights
    weighted_matrix = normalized_matrix * weights
    
    # Step 3: Determine ideal solutions
    ideal_best = np.zeros(weighted_matrix.shape[1])
    ideal_worst = np.zeros(weighted_matrix.shape[1])
    
    for j in range(weighted_matrix.shape[1]):
        if criteria_types[j] == 'benefit':
            ideal_best[j] = np.max(weighted_matrix[:, j])
            ideal_worst[j] = np.min(weighted_matrix[:, j])
        else:
            ideal_best[j] = np.min(weighted_matrix[:, j])
            ideal_worst[j] = np.max(weighted_matrix[:, j])
    
    # Step 4: Calculate distances
    distances_best = np.sqrt(np.sum((weighted_matrix - ideal_best) ** 2, axis=1))
    distances_worst = np.sqrt(np.sum((weighted_matrix - ideal_worst) ** 2, axis=1))
    
    # Step 5: Calculate relative closeness
    relative_closeness = distances_worst / (distances_best + distances_worst)
    
    # Step 6: Rank alternatives
    rankings = np.argsort(relative_closeness)[::-1]  # Descending order
    
    return {
        'scores': relative_closeness,
        'rankings': rankings,
        'normalized_matrix': normalized_matrix,
        'weighted_matrix': weighted_matrix,
        'ideal_solutions': (ideal_best, ideal_worst)
    }
```

### 8.4 Sensitivity Analysis

#### Weight Sensitivity Testing
```python
def sensitivity_analysis(decision_matrix, base_weights, criteria_types, variation_percent=0.1):
    """
    Perform sensitivity analysis by varying weights
    """
    base_results = topsis_algorithm(decision_matrix, base_weights, criteria_types)
    sensitivity_results = {}
    
    for i, criterion in enumerate(criteria_types):
        # Increase weight by variation_percent
        varied_weights = base_weights.copy()
        variation = base_weights[i] * variation_percent
        varied_weights[i] += variation
        
        # Normalize weights to sum to 1
        varied_weights = varied_weights / np.sum(varied_weights)
        
        # Run TOPSIS with varied weights
        varied_results = topsis_algorithm(decision_matrix, varied_weights, criteria_types)
        
        sensitivity_results[f'criterion_{i}_increased'] = {
            'weights': varied_weights,
            'rankings': varied_results['rankings'],
            'rank_changes': np.abs(base_results['rankings'] - varied_results['rankings'])
        }
    
    return sensitivity_results
```

### 8.5 Advantages and Limitations

#### Advantages of TOPSIS for District Scoring

1. **Compensatory Nature**: Poor performance in one criterion can be balanced by excellence in others
2. **Quantitative Results**: Provides numerical scores for objective comparison
3. **Flexibility**: Accommodates various criterion types and weighting schemes  
4. **Scalability**: Handles large numbers of alternatives and criteria efficiently
5. **Transparency**: Clear mathematical foundation enables result interpretation

#### Limitations and Mitigation Strategies

1. **Subjectivity in Weights**
   - **Limitation**: Weight assignment relies on subjective judgment
   - **Mitigation**: Use structured approaches (AHP, stakeholder workshops, sensitivity analysis)

2. **Normalization Sensitivity**
   - **Limitation**: Results can vary with different normalization methods
   - **Mitigation**: Test multiple normalization approaches, choose most appropriate for data

3. **Rank Reversal Problem**
   - **Limitation**: Adding/removing alternatives may change rankings
   - **Mitigation**: Use modified TOPSIS variants, validate results with multiple scenarios

4. **Linear Aggregation Assumption**
   - **Limitation**: Assumes criteria can be linearly combined
   - **Mitigation**: Consider non-linear variants or hybrid approaches for complex relationships

### 8.6 Validation and Quality Assurance

#### Result Validation Checklist
- [ ] Weights sum to 1.0
- [ ] Criteria properly classified as benefit/cost
- [ ] Normalization applied consistently
- [ ] Distance calculations verified
- [ ] Relative closeness values within [0,1] range
- [ ] Rankings logically consistent with input data
- [ ] Sensitivity analysis shows stable results
- [ ] Stakeholder validation completed

#### Performance Metrics
```python
def calculate_performance_metrics(topsis_results, ground_truth=None):
    """
    Calculate performance metrics for TOPSIS results
    """
    scores = topsis_results['scores']
    
    metrics = {
        'score_range': np.max(scores) - np.min(scores),
        'score_std': np.std(scores),
        'discrimination_power': len(np.unique(scores)) / len(scores),
        'top_3_threshold': np.percentile(scores, 70)
    }
    
    if ground_truth is not None:
        # Calculate correlation with ground truth rankings
        from scipy.stats import spearmanr
        correlation, p_value = spearmanr(topsis_results['rankings'], ground_truth)
        metrics['ground_truth_correlation'] = correlation
        metrics['correlation_p_value'] = p_value
    
    return metrics
```

## Conclusion

TOPSIS methodology provides a robust framework for apartment district scoring systems, offering systematic evaluation of multiple conflicting criteria with transparent mathematical foundations. The method's compensatory nature and flexibility make it particularly suitable for real estate applications where trade-offs between price, location, amenities, and other factors are essential.

Recent developments in 2024-2025 demonstrate the continued evolution of TOPSIS methodology, with advanced fuzzy logic integration and hybrid approaches addressing traditional limitations. For apartment district scoring applications, careful attention to data quality, appropriate normalization techniques, and systematic weight assignment ensures reliable and actionable results.

The implementation guidance provided offers practical approaches for handling mixed criteria types, user preference integration, and result validation, enabling effective deployment in real-world apartment selection scenarios.

---

*Generated with comprehensive research on TOPSIS methodology and recent academic developments (2024-2025)*



## 2️⃣ PROMETHEE II - Preference Ranking Organization Method for Enrichment Evaluation

## Overview and Theoretical Background
PROMETHEE II (Preference Ranking Organization Method for Enrichment Evaluation) is an outranking method in Multi-Criteria Decision Making (MCDM), developed by Jean-Pierre Brans and Bertrand Mareschal in the early 1980s.  
It is used to rank alternatives by comparing them pairwise across multiple criteria.  

- **PROMETHEE I**: Provides a partial ranking (some alternatives may be incomparable).  
- **PROMETHEE II**: Provides a complete ranking based on **net outranking flow**.  
- Uses **preference functions** to translate differences on each criterion into preference degrees ranging from 0 to 1.

Useful references:  
- [Wikipedia: PROMETHEE & GAIA](https://en.wikipedia.org/wiki/PROMETHEE)

---


## Mathematical / Formal Model

Let:  

- \( A = \{a_1, a_2, ..., a_n\} \) be the set of alternatives.  
- \( F = \{f_1, f_2, ..., f_q\} \) be the set of criteria.  

For each pair of alternatives \((a_i, a_j)\) and criterion \(f_k\), define the difference:  
\[
d_k(a_i, a_j) = f_k(a_i) - f_k(a_j)
\]  

A **preference function** \(P_k(d_k(a_i, a_j))\) maps \(d_k\) to a value in \([0,1]\), expressing how much \(a_i\) is preferred over \(a_j\) on criterion \(k\).

**Flow calculations**:  
\[
\phi^+(a_i) = \frac{1}{n-1} \sum_{j \neq i} \sum_{k=1}^{q} w_k \, P_k(d_k(a_i, a_j))
\]  
\[
\phi^-(a_i) = \frac{1}{n-1} \sum_{j \neq i} \sum_{k=1}^{q} w_k \, P_k(d_k(a_j, a_i))
\]  
\[
\phi(a_i) = \phi^+(a_i) - \phi^-(a_i)
\]  

Ranking is obtained by ordering alternatives by **decreasing net flow** \(\phi(a_i)\).  

---

## Preference Functions

Different functions can be used depending on how differences are treated:

- Usual (step function)
- U-shape
- V-shape
- Level
- Linear
- Gaussian  

Thresholds may be required: **indifference \(q\), preference \(p\), or other parameters**.

---

## Flow Calculations & Complete Ranking

1. Compute all \(\phi^+(a_i)\) and \(\phi^-(a_i)\).  
2. Calculate net flows \(\phi(a_i) = \phi^+ - \phi^-\).  
3. Alternatives with higher net flows are ranked higher.  

---

## Implementation Considerations

- **Normalization**: Normalize criteria values if scales differ.  
- **Choice of preference function**: Impacts sensitivity of ranking.  
- **Weight assignment**: Crucial for results.  
- **Computational complexity**: Naive: \(O(n^2 q)\). Some algorithms improve to \(O(q n \log n)\).  
- **Sensitivity analysis**: Recommended to test stability of rankings.

---

## Python Implementation (Berlin District Example)

```python
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# --- Step 1: Synthetic data ---
districts = pd.DataFrame({
    "listing_id": [...],
    "district_id": [...],
    "number_of_rooms": [...],
    "price_euro": [...],
    ...
})

# --- Step 2: User preferences ---
user_request = [
    {"priority": 3, "parameter": "price_euro", "price_euro_value": 2000},
    {"priority": 3, "parameter": "number_of_rooms", "number_of_rooms_value": 2},
    {"priority": 1, "parameter": "number_of_parks", "number_of_parks_value": np.nan},
    {"priority": 2, "parameter": "destination_to_the_nearest_park", "destination_to_the_nearest_park_value": 0.9},
    {"priority": 2, "parameter": "destination_to_the_nearest_pool", "destination_to_the_nearest_pool_value": 0.9}
]
weights = {req["parameter"]: req["priority"] for req in user_request}
criteria_type = {
    "price_euro": "min",
    "number_of_rooms": "max",
    "number_of_parks": "max",
    "destination_to_the_nearest_park": "min",
    "destination_to_the_nearest_pool": "min"
}

# --- Step 3: Filter listings ---
filtered = districts.copy()
filtered = filtered[
    (filtered["number_of_rooms"] == 2) &
    (filtered["price_euro"] <= 2000)
]

# --- Step 4: Aggregate by district ---
agg = filtered.groupby("district_id").agg({
    "price_euro": "mean",
    "number_of_rooms": "mean",
    "number_of_parks": "mean",
    "destination_to_the_nearest_park": "mean",
    "destination_to_the_nearest_pool": "mean"
}).reset_index().rename(columns={"price_euro": "avg_price_euro"})

# --- Step 5: Normalize and compute PROMETHEE II scores ---
def normalize(series, benefit=True):
    if series.max() == series.min(): return np.ones_like(series)
    return (series - series.min()) / (series.max() - series.min()) if benefit else (series.max() - series) / (series.max() - series.min())

for crit, crit_type in criteria_type.items():
    column_name = "avg_price_euro" if crit == "price_euro" else crit
    agg[f"score_{crit}"] = normalize(agg[column_name], benefit=(crit_type=="max"))

# Pairwise comparisons
n = len(agg)
phi_plus, phi_minus = np.zeros(n), np.zeros(n)
for i in range(n):
    for j in range(n):
        if i == j: continue
        for crit in criteria_type.keys():
            diff = agg.loc[i, f"score_{crit}"] - agg.loc[j, f"score_{crit}"]
            if diff > 0: phi_plus[i] += weights[crit]
            elif diff < 0: phi_minus[i] += weights[crit]

phi_plus /= (n-1)
phi_minus /= (n-1)
net_flow = phi_plus - phi_minus
net_flow_scaled = (net_flow - net_flow.min()) / (net_flow.max() - net_flow.min())
agg["promethee_score"] = net_flow_scaled
agg["rank"] = agg["promethee_score"].rank(ascending=False, method="dense").astype(int)

# --- Step 6: Display ranking ---
final_ranking = agg.sort_values("rank").reset_index(drop=True)
print(final_ranking[["rank","district_id","promethee_score","avg_price_euro","number_of_rooms",
                     "number_of_parks","destination_to_the_nearest_park","destination_to_the_nearest_pool"]])

# --- Step 7: Visualization ---
plt.figure(figsize=(8,5))
sns.barplot(x="district_id", y="promethee_score", data=final_ranking)
plt.title("PROMETHEE II Scores per District (User-Filtered)")
plt.xlabel("District ID")
plt.ylabel("PROMETHEE Score (0-1)")
plt.ylim(0,1.1)
plt.show()


```

## PROMETHEE II — Example Output

### User-Filtered Ranking
Based on user preferences (e.g., price ≤ 2000€ and 2 rooms), the PROMETHEE II ranking of Berlin districts is:

| Rank | District ID | PROMETHEE Score | Avg Price (€) | Rooms | Parks | Dist. to Park | Dist. to Pool |
|------|------------|----------------|---------------|-------|-------|---------------|---------------|
| 1    | 11004004   | 1.00           | 1800          | 2     | 3     | 0.5           | 1.5           |
| 2    | 11008008   | 0.00           | 1900          | 2     | 10    | 1.2           | 3.0           |

---

### General Ranking (All Districts, Equal Weights)
PROMETHEE II can also rank all districts **without filtering**, using equal weights for all criteria.  
This provides a **baseline ranking** for comparison and highlights top districts based on multiple criteria simultaneously.

- Normalized PROMETHEE scores (0–1) allow direct comparison  
---

### Conclusion
- PROMETHEE II effectively produces a **complete, interpretable ranking** of alternatives based on multiple criteria  
- User-defined priorities allow **personalized recommendations**  
- General ranking offers a **baseline for benchmarking** and decision support  
- Scores can be visualized to easily identify **top districts** and trade-offs between criteria


##  3️⃣ AHP — Analytic Hierarchy Process

This project demonstrates a **district ranking system** using the **Analytic Hierarchy Process (AHP)** method based on user preferences and multiple criteria.  

It helps decision-makers identify the best districts according to **weighted factors**.

---

## 📑 Table of Contents (AHP Section)

1. [Overview](#overview)  
2. [User Preferences](#user-preferences)  
3. [AHP Hierarchy](#ahp-hierarchy)  
4. [Criteria Weights and Diagnostics](#criteria-weights-and-diagnostics)  
5. [District Data](#district-data)  
6. [Normalization and Scoring](#normalization-and-scoring)  
7. [Final Ranking](#final-ranking)  
8. [Top Drivers](#top-drivers)  
9. [How to Run](#how-to-run)  

---

## Overview

The **AHP method** is used to rank districts based on multiple criteria, including housing, safety, transport, amenities, and accessibility.  
Each criterion is weighted according to its importance, and sub-criteria capture details like price, rooms, parks, etc.  

The ranking is computed using:  
- Main criteria weights  
- Sub-criteria local weights  
- Global weights  
- Normalization (benefit vs. cost)  
- Weighted scoring  

---

## User Preferences

Example user preferences:  

| Parameter | Priority | User Value |  
|-----------|----------|------------|  
| price     | 3        | 2000 €     |  
| rooms     | 3        | 2          |  
| parks     | 1        | N/A        |  
| distance_to_park | 2 | 0.9 km     |  
| distance_to_wellness_center | 2 | 0.9 km |  

---

## AHP Hierarchy

**Main Criteria**: Housing, Safety, Transport, Amenities, Accessibility.  

**Sub-Criteria (Examples)**:  
- Housing: price, rooms  
- Safety: safety index  
- Transport: U-Bahn lines, bus/tram stops  
- Amenities: schools, kindergartens, hospitals, parks, supermarkets, pools, universities  
- Accessibility: distance to city center, schools, hospitals, U-Bahn, etc.  

---

## Criteria Weights and Diagnostics

Example diagnostic table with **global leaf weights**:  

| Main | Leaf | Local Weight | CR | Global Weight | Type |  
|------|------|--------------|----|---------------|------|  
| Housing | price_euro | 0.8 | 0.0 | 0.327 | Cost |  
| Safety | safety | 1.0 | 0.0 | 0.169 | Benefit |  
| Housing | number_of_rooms | 0.2 | 0.0 | 0.082 | Benefit |  
| Transport | number_of_ubahn_lines | 0.667 | 0.0 | 0.077 | Benefit |  

- **CR (Consistency Ratio)**: should be <0.1  
- **Global weight**: contribution of each leaf criterion to final score  

---

## District Data

Example dataset:  

| district | price_euro | safety | rooms | … |  
|----------|------------|--------|-------|---|  
| A        | 1000       | 0.8    | 2     | … |  
| B        | 1200       | 0.6    | 3     | … |  
| C        | 900        | 0.9    | 4     | … |  

---

## Normalization and Scoring

- Benefit features: \((x - min)/(max - min)\)  
- Cost features: \((max - x)/(max - min)\)  

Final score = weighted sum of normalized features.  

---

## Final Ranking

| district | Final Score |  
|----------|-------------|  
| C        | 0.864       |  
| A        | 0.612       |  
| B        | 0.042       |  

---

## Top Drivers

| district | Top Drivers |  
|----------|-------------|  
| C        | price, safety, transport |  
| A        | price, safety |  
| B        | price, safety |  

---

## Conclusion

- The **AHP method** provides a systematic and transparent approach to ranking districts based on multiple criteria and user preferences.  
- By combining **main criteria weights** and **sub-criteria local weights**, AHP captures both overall priorities and fine-grained details.  
- **Normalization** ensures comparability between benefit and cost criteria, producing meaningful scores.  
- The **final ranking** allows decision-makers to easily identify top districts while understanding the **key drivers** behind each score.  
- Diagnostic measures like **Consistency Ratio (CR)** ensure that the pairwise comparisons are reliable and consistent.  
- Overall, AHP is a **flexible, interpretable, and robust tool** for multi-criteria decision-making in urban planning and housing selection.



