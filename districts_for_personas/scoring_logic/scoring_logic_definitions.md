# Scoring Logic Definitions — District Ranking (Sub-Issue 2 • Output 1)

This document defines the **common scoring framework** used to rank Berlin districts per persona.
It fulfills **Output 1: Markdown Documentation**, consisting of:

- The agreed-upon **Mathematical Formula** for general ranking.
- A **Technical Mapping Table** per persona.

**Current implementation status:** Proof of Concept (PoC) implemented for **Business Professionals**
in `experimental_metric_calculation.ipynb`.

---

## 1) The agreed-upon Mathematical Formula for general ranking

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
Metrics are engineered at district level to make signals comparable across districts.

#### 1.3.1 Raw signal (per district)
Start with a raw, district-level signal `c_i(d)`:
- `c_i(d) = COUNT(*)` per `district_id`
- `c_i(d) = SUM(capacity)` per `district_id` (if available), else `COUNT(*)`

#### 1.3.2 Density (size-corrected signal)
Convert raw counts to **density** to correct for district size:
- `density_i(d) = c_i(d) / A(d)`

If density is the only signal used for metric `i`, then define:
- `x_i(d) = density_i(d)`

#### 1.3.3 Diversity (variety) metric
When **variety** matters, add a diversity signal to avoid rewarding only volume.

Two common options (choose one per data layer):

- **Distinct categories count (simple):**
  `div_i(d) = COUNT(DISTINCT category)` per `district_id`

- **Shannon entropy (richer):**
  Measures how **balanced** the category mix is (higher when categories are more evenly distributed).

  1) Compute category shares within district `d`:
     `p_k(d) = n_k(d) / Σ_k n_k(d)`
     where `n_k(d)` is the count (or weight) for category `k` in district `d`.

  2) Entropy:
     `H(d) = - Σ_k p_k(d) · log(p_k(d))`

  **Implementation notes:**
  - Use `log` base *e* (natural log) or base 2; be consistent.
  - Treat `p_k(d)=0` as contributing `0` (i.e., skip terms where `p_k(d)=0`).
  - Optional (recommended) to map entropy to `[0,1]` by dividing by the maximum entropy:
    `H_norm(d) = H(d) / log(K_d)` where `K_d` is the number of observed categories in district `d`.

**Normalization:** define a diversity signal `diversity_i(d)` (distinct count, `H(d)`, or `H_norm(d)`) and normalize it across districts using the same **Min–Max** logic to obtain `diversity_norm_i(d)` (apply inversion if the metric is defined as “lower is better”).

**When to use which:**
- Use **distinct categories count** when you only need the *number* of different categories present.
- Use **Shannon entropy** when you want to reward *balanced variety* (i.e., categories are evenly distributed), not just presence.

#### 1.3.4 Hybrid Density + Diversity
Define normalized components:
- `density_norm_i(d) = MinMax(density_i(d))`
- `diversity_norm_i(d) = MinMax(diversity_i(d))`

Then combine them when both **volume** and **variety** matter:
- `x_i(d) = α · density_norm_i(d) + (1 - α) · diversity_norm_i(d)`

Because this is a convex combination of values in `[0,1]`, the resulting `x_i(d)` is already in `[0,1]` and **does not require an additional Min–Max normalization step**.

> TODO: define `α` per persona (e.g., 0.5/0.5) and specify which diversity formula is used for each data layer.

### 1.4 Normalization (Min–Max)

Apply Min–Max to engineered metrics `x_i(d)` that are not already normalized (e.g., densities, coverages, distances). If `x_i(d)` is defined as a hybrid of already-normalized components (see 1.3.4), skip this step for that metric.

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
**Business Professionals** (macro-segment: *Economic Actors*) using four **positive**, **density-only** metrics.

> This PoC does **not** use diversity/entropy or hybrid metrics. For each metric `i`, we set
> `x_i(d) = density_i(d)` and then compute `N_i(d) = MinMax(x_i(d))`.

### 2.1 Raw signals & engineering (per district `d`)
**Area denominator:** `A(d) = berlin_statistics.regional_statistics.total_area_ha` using the latest available year (`MAX(year)`), joined by `district_id`.

For each metric we compute a raw signal `c_i(d)` and then convert it to density:

- **Exhibition centers**
  - `c_exhibition(d) = COUNT(*)` from `berlin_source_data.exhibition_centers`
  - `exhibition_density(d) = c_exhibition(d) / A(d)`

- **Business venues**
  - Filter: `lower(category) LIKE ANY ('%business%','%conference%','%coworking%')`
  - `c_business_venues(d) = COUNT(*)` from `berlin_source_data.venues` with the filter
  - `business_venues_density(d) = c_business_venues(d) / A(d)`

- **U-Bahn stops**
  - `c_ubahn(d) = COUNT(*)` from `berlin_source_data.ubahn`
  - `ubahn_density(d) = c_ubahn(d) / A(d)`

- **Parking supply**
  - `parking_supply(d) = SUM(parking_spaces.capacity)` if `capacity` exists, otherwise `COUNT(*)`
  - `parking_density(d) = parking_supply(d) / A(d)`

### 2.2 Normalization
Each density metric is Min–Max normalized across all districts (with safeguard `max==min → 0`).
All metrics are **higher-is-better**, so no inversion is applied.

### 2.3 Weighted score (PoC weights sum to 1.0)
- `Score(BusinessProfessionals, d) = 0.35·N_exhibition(d) + 0.30·N_business_venues(d) + 0.20·N_ubahn(d) + 0.15·N_parking(d)`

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

---

## 5) Template (to extend to additional personas)

Copy the block below for each new persona:

### Technical Mapping Table — <Persona Name>

| Persona | Data Layer (Table) | Column / Filter | Metric Logic | Weight |
|---|---|---|---|---:|
| <Persona Name> | <schema.table> | <filter> | <Density/Coverage/Accessibility definition> | <0.xx> |

> Ensure weights sum to **1.0** and specify direction (positive vs inverted) when applicable.