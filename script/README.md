# AHP-Based District Ranking Project

This project demonstrates a **district ranking system** using the **Analytic Hierarchy Process (AHP)** method based on user preferences and multiple criteria. It helps decision-makers identify the best districts according to weighted factors.

---

## Table of Contents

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

The **AHP method** is used to rank districts based on multiple criteria, including housing, safety, transport, amenities, and accessibility. Each criterion is weighted according to its importance, and sub-criteria are included to capture specific features like price, number of rooms, number of parks, etc. 

The final ranking is computed using:

1. **Main criteria weights** – importance of categories.  
2. **Sub-criteria local weights** – importance of individual features.  
3. **Global leaf weights** – combination of main and local weights.  
4. **Normalization** – Benefit features are scaled higher for better values, Cost features are scaled higher for lower values.  
5. **Weighted scoring** – districts receive a final score based on normalized and weighted features.

---

## User Preferences

The system considers **user-specific priorities**:

| Parameter                                | Priority | User Value |
|------------------------------------------|----------|------------|
| price                                    | 3        | 2000 €     |
| number_of_rooms                          | 3        | 2          |
| parks                                    | 1        | N/A        |
| distination_to_the_nearest_park          | 2        | 0.9 km     |
| distination_to_the_nearest_wellness_center | 2      | 0.9 km     |

---

## AHP Hierarchy

**Main Criteria:**

1. Housing  
2. Safety  
3. Transport  
4. Amenities  
5. Accessibility  

**Sub-Criteria (Leaf Criteria):**

- **Housing:** price_euro, number_of_rooms  
- **Safety:** safety  
- **Transport:** number_of_ubahn_lines, number_of_bus_tram_stops  
- **Amenities:** number_of_schools, number_of_kindergartens, number_of_parks, number_of_banks, number_of_hospitals, number_of_supermarkets, number_of_pools, number_of_universities  
- **Accessibility:** distination_to_city_center, distination_to_the_nearest_school, distination_to_the_nearest_park, distination_to_the_nearest_kindergarten, distination_to_the_nearest_ubahn, distination_to_the_nearest_hospital  

---

## Criteria Weights and Diagnostics

**Diagnostic Table Example (Global Leaf Weights)**

| Main        | Leaf                              | Local Weight | CR     | Global Weight | Type   |
|------------ |----------------------------------|-------------|--------|---------------|--------|
| Housing     | price_euro                        | 0.8         | 0.0    | 0.327         | Cost   |
| Safety      | safety                            | 1.0         | 0.0    | 0.169         | Benefit|
| Housing     | number_of_rooms                   | 0.2         | 0.0    | 0.082         | Benefit|
| Transport   | number_of_ubahn_lines             | 0.667       | 0.0    | 0.077         | Benefit|
| Amenities   | number_of_schools                 | 0.240       | 0.0068 | 0.057         | Benefit|
| ...         | ...                               | ...         | ...    | ...           | ...    |

- **Local Weight:** relative importance of leaf within its main criterion  
- **CR (Consistency Ratio):** measures the consistency of pairwise comparisons (should ideally be <0.1)  
- **Global Weight:** contribution of the leaf criterion to the final score  
- **Type:** Benefit = higher better, Cost = lower better  

---

## District Data

Example district dataset:

| district | price_euro | safety | number_of_rooms | ... |
|--------- |------------|--------|----------------|-----|
| A        | 1000       | 0.8    | 2              | ... |
| B        | 1200       | 0.6    | 3              | ... |
| C        | 900        | 0.9    | 4              | ... |

> Each feature corresponds to a leaf criterion in the hierarchy.

---

## Normalization and Scoring

- **Benefit Features:** scaled as `(value - min) / (max - min)`  
- **Cost Features:** scaled as `(max - value) / (max - min)`  

**Weighted Scores:**  
Each normalized feature is multiplied by its **global weight**. The **Final Score** for each district is the sum of all weighted features.

---

## Final Ranking

| district | Final Score |
|--------- |------------|
| C        | 0.864      |
| A        | 0.612      |
| B        | 0.042      |

- District C ranks highest because it performs best across high-weighted criteria (e.g., price, safety, transport).  
- District B ranks lowest due to worse performance on top-weighted features.

---

## Top Drivers

| district | Top Drivers                           |
|--------- |--------------------------------------|
| C        | price_euro, safety, number_of_ubahn_lines |
| A        | price_euro, safety, number_of_ubahn_lines |
| B        | price_euro, safety, number_of_ubahn_lines |

- Top drivers highlight **which criteria most influence the final ranking**.

---

## How to Run

1. Open **VS Code**  
2. Create a new file `ahp.ipynb`
3. Copy the **Python code** into the notebook/script  
4. Run the notebook cells sequentially  
5. View **diagnostics** and **final rankings**  
6. Optionally modify **user preferences** or **district data** for testing  

---

This workflow ensures a transparent **multi-criteria decision-making process** using AHP, with explanations for each step and top contributing features.

