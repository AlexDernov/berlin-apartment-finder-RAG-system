# Scoring Logic Definitions

This document presents a **common scoring framework** proposal to rank Berlin districts per persona.

Consisting of:

- **Mathematical Formula** for general ranking.
- **Technical Mapping Table** per persona using the *"Economic Actors"* macro-segment as an example.

Proof of Concept (PoC) implemented for *Business Professionals*
in `experimental_metric_calculation.ipynb`.

---

## 1) The Mathematical Formula for general ranking

This project uses a **Multi-Criteria Decision Making (MCDM)** approach based on a
**Weighted Sum Model (WSM)** over **Min–Max normalized** district-level metrics.

### 1.1 Notation
- `d ∈ D`: district (identified by `district_id`)
- `p`: persona
- `i = 1..m`: metric index for persona `p`
- `c_i(d)`: raw aggregated signal for metric `i` in district `d` (e.g., counts or sums)
- `A(d)`: district area used as denominator for density metrics
- `x_i(d)`: engineered metric value for district `d`
- `N_i(d)`: normalized metric value in `[0,1]`
- `w_{p,i}`: weight of metric `i` for persona `p` (weights per persona sum to 1)
- `Score(p,d)`: final persona score for district `d`

### 1.2 Area definition (PoC reference)
For the PoC:
- `A(d) = berlin_statistics.regional_statistics.total_area_ha` for the **latest available year** (`MAX(year)`),
  joined by `district_id`.

### 1.3 Metric engineering (raw → comparable signals)
Metrics are engineered at district level, typically as **densities** to correct for district size.

- Raw extraction (examples):
  - `c_i(d) = COUNT(*)` per `district_id`
  - `c_i(d) = SUM(capacity)` per `district_id` (if available), else `COUNT(*)`

- Density transformation (PoC pattern):
  - `x_i(d) = c_i(d) / A(d)`

### 1.4 Normalization (Min–Max)
For each metric `x_i(d)` computed across all districts:

Let:
- `min_i = min_d x_i(d)`
- `max_i = max_d x_i(d)`

Then:
- `MinMax_i(d) = (x_i(d) - min_i) / (max_i - min_i)`

**No-variation safeguard (as implemented in PoC):**
- If `max_i == min_i`, set `MinMax_i(d) = 0` for all districts.

### 1.5 Preference direction (general framework)
- **Higher-is-better (positive metrics):** `N_i(d) = MinMax_i(d)`
- **Lower-is-better (negative metrics; e.g., crime/noise/rent):** `N_i(d) = 1 - MinMax_i(d)`

> Note: the current PoC uses only **positive** metrics.

### 1.6 Weighted scoring (persona score)
For a persona `p`, the final district score is a weighted sum of normalized metrics:

- `Score(p,d) = Σ_i [ w_{p,i} * N_i(d) ]`

with the constraint:
- `Σ_i w_{p,i} = 1.0`

### 1.7 Ranking
For each persona `p`, districts are ranked by sorting `Score(p,d)` in **descending** order.

---

## 2) Applied Example (PoC: Business Professionals)

In the PoC notebook (`experimental_metric_calculation.ipynb`), we compute a district score for the persona
**Business Professionals** (macro-segment: *Economic Actors*) using four **positive** density-based metrics.

### 2.1 Raw signals & engineering (per district `d`)
- `exhibition_density(d) = COUNT(berlin_source_data.exhibition_centers) / A(d)`
- `business_venues_density(d) = COUNT(berlin_source_data.venues WHERE lower(category) LIKE ANY ('%business%','%conference%','%coworking%')) / A(d)`
- `ubahn_density(d) = COUNT(berlin_source_data.ubahn) / A(d)`
- `parking_density(d) = parking_supply(d) / A(d)`
  - `parking_supply(d) = SUM(parking_spaces.capacity)` if `capacity` exists, otherwise `COUNT(*)`

### 2.2 Normalization
Each density metric is Min–Max normalized across all districts (with safeguard `max==min → 0`).

### 2.3 Weighted score (PoC weights sum to 1.0)
- `Score(BusinessProfessionals, d) = 0.35·N_exhibition(d) + 0.30·N_business_venues(d) + 0.20·N_ubahn(d) + 0.15·N_parking(d)`

> Ensure weights sum to **1.0** and specify direction (positive vs inverted) when applicable.

---

## 3) A Technical Mapping Table per persona

### Technical Mapping Table — Business Professionals (PoC)

| Persona | Data Layer (Table) | Column / Filter | Metric Logic | Weight |
|---|---|---|---|---:|
| Business Professionals | berlin_source_data.exhibition_centers | (none) | Density: Count / Area (`COUNT(*) / A(d)`) | 0.35 |
| Business Professionals | berlin_source_data.venues | `lower(category) LIKE ANY ('%business%','%conference%','%coworking%')` | Density: Count / Area (`COUNT(*) / A(d)`) | 0.30 |
| Business Professionals | berlin_source_data.ubahn | (none) | Density: Count / Area (`COUNT(*) / A(d)`) | 0.20 |
| Business Professionals | berlin_source_data.parking_spaces | `capacity` if exists else `COUNT(*)` | Density: Supply / Area (`SUM(capacity)/A(d)` else `COUNT(*)/A(d)`) | 0.15 |

> **Area definition (PoC):** `A(d) = total_area_ha` from `berlin_statistics.regional_statistics` (latest year, joined by `district_id`).

---

## 4) Conventions, assumptions, and edge cases

### 4.1 Naming conventions (recommended)
- Engineered densities: `*_density`
- Normalized metrics: `*_norm`
- Persona score: `*_score`

### 4.2 Data handling assumptions (PoC)
- Missing joined metric values are treated as 0 (via `COALESCE` in SQL or fill in pandas).
- All districts have a valid `A(d) > 0` for the latest year.

### 4.3 Implemented edge cases
- Min–Max: if `max == min`, normalized values are set to 0 for all districts.
- Parking capacity: if `capacity` column is absent, fallback to `COUNT(*)`.

