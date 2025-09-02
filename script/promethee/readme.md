# 🌟 PROMETHEE II Ranking of Berlin Districts

## 📌 Project Overview

This project uses **PROMETHEE II (Preference Ranking Organization Method for Enrichment Evaluations)** to rank Berlin districts based on **user-defined preferences** such as price, number of rooms, number of parks, and distances to amenities.  

PROMETHEE II is a **multi-criteria decision-making (MCDM) method** that calculates a **net flow score** for each alternative, reflecting its overall performance across all selected criteria. Unlike PROMETHEE I, it produces a **complete, unambiguous ranking**.

---

## 📌 Why PROMETHEE II?

- **Complete Ranking:** Provides a single, clear ranking of all alternatives.  
- **Handles Multiple Criteria:** Works with benefit (maximize) and cost (minimize) criteria with user-defined weights.  
- **Pairwise Comparison:** Evaluates each alternative relative to all others.  
- **Transparent & Interpretable:** Net flow scores highlight strengths and weaknesses.  
- **Flexible & Scalable:** Easily adjust weights and scale scores for visualization.

---

## 📌 Dataset

Synthetic data represents Berlin districts, including:

- `price_euro`: Average price per listing  
- `number_of_rooms`: Number of rooms  
- `number_of_parks`: Number of parks  
- `destination_to_the_nearest_park`: Distance to nearest park  
- `destination_to_the_nearest_pool`: Distance to nearest pool  

Other district amenities and safety scores are included for potential expansion.

---

## 📌 User Preferences

Users define **priorities (weights)** and optional filters:

```python
user_request = [
    {"priority": 3, "parameter": "price_euro", "price_euro_value": 2000},
    {"priority": 3, "parameter": "number_of_rooms", "number_of_rooms_value": 2},
    {"priority": 1, "parameter": "number_of_parks"},
    {"priority": 2, "parameter": "destination_to_the_nearest_park"},
    {"priority": 2, "parameter": "destination_to_the_nearest_pool"}
]
```

## 📌 Methodology

Filter districts based on user criteria.

Aggregate data by district (compute averages).

Normalize criteria to 0–1 scale (benefit/cost).

Pairwise comparisons between districts for each criterion.

Compute positive flow (phi+), negative flow (phi−), and net flow (phi+ − phi−).

Scale net flow between 0–1 for intuitive interpretation.

Rank districts based on scaled net flow scores.

## 📌 Python Implementation

Libraries used: pandas, numpy, matplotlib, seaborn.

PROMETHEE II computed from scratch with pairwise comparisons and user-defined weights.

Scaled net flow scores enable easy visualization and interpretation.


## 📌 Output

Final ranking includes:

rank: District rank (1 = best)

district_id: Unique district identifier

promethee_score: Scaled net flow score (0–1)

Criteria averages: avg_price_euro, number_of_rooms, number_of_parks, distances to park and pool

## 📌 Advantages

Transparent ranking based on relative performance.

Allows weighted user preferences for tailored results.

Easy to visualize and interpret.

Fully scalable and flexible for additional criteria.
