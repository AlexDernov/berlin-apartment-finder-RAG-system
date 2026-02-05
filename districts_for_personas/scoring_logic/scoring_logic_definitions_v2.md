# Scoring Logic Definitions — Neighborhood Ranking
(Aligned with `experimental_metric_calculation_output2_aligned.ipynb`)
---

This document defines the **common scoring framework** used to rank **neighborhoods** per persona.

It consists of:

- **Mathematical Formula** for general ranking.
- **Technical Mapping Table** per persona (PoC: *Economic Actors* macro‑segment).

**Current implementation status:** PoC implemented in `experimental_metric_calculation_output2_aligned.ipynb`.

---

## 1) The Mathematical Formula for general ranking

This project uses a **Multi‑Criteria Decision Making (MCDM)** approach based on a
**Weighted Sum Model (WSM)** over **Min–Max normalized** neighborhood‑level metrics.

### 1.1 Notation
- `n ∈ N`: neighborhood (identified by `neighborhood_id`)
- `p`: persona
- `i = 1..m`: metric index for persona `p`
- `c_i(n)`: raw aggregated signal for metric `i` in neighborhood `n` (e.g., counts or sums)
- `A(n)`: neighborhood area used as denominator for density metrics
- `x_i(n)`: engineered metric value for neighborhood `n`
- `N_i(n)`: normalized metric value in `[0,1]`
- `w_{p,i}`: weight of metric `i` for persona `p` (weights per persona sum to 1)
- `Score(p,n)`: final persona score for neighborhood `n`

### 1.2 Area definition (PoC reference)
For the PoC (aligned with the notebook):
- `A(n)` is derived from `berlin_source_data.neighborhoods.geometry`
- Computed as **km²** using:
  - `ST_SRID(geometry)`
  - `ST_Area(ST_Transform(geometry, 25833)) / 1,000,000.0`

### 1.3 Metric engineering (raw → comparable signals)
Metrics are engineered at **neighborhood level**, typically as **densities** to correct for area.

#### 1.3.1 Raw signal (per neighborhood)
Start with a raw, neighborhood‑level signal `c_i(n)`:
- `c_i(n) = COUNT(*)` per `neighborhood_id`
- `c_i(n) = SUM(capacity)` per `neighborhood_id` (if available), else `COUNT(*)`

#### 1.3.2 Density (size‑corrected signal)
Convert raw counts to **density** to correct for neighborhood size:
- `density_i(n) = c_i(n) / A(n)`

If density is the only signal used for metric `i`, then define:
- `x_i(n) = density_i(n)`

#### 1.3.3 Diversity (variety) metric
When **variety** matters, add a diversity signal to avoid rewarding only volume.

For the PoC, **Business Venues** uses a simple diversity proxy:
- `diversity(n) = COUNT(DISTINCT category) / COUNT(*)`

#### 1.3.4 Hybrid Density + Diversity (PoC)
Define normalized components:
- `density_norm(n) = MinMax(density(n))`
- `diversity_norm(n) = MinMax(diversity(n))`

Combine them when both **volume** and **variety** matter:
- `x_i(n) = 0.7 · density_norm(n) + 0.3 · diversity_norm(n)`

Because this is a convex combination of values in `[0,1]`, the resulting `x_i(n)` is already in `[0,1]`.

### 1.4 Normalization (Min–Max)
For each metric `x_i(n)` computed across all neighborhoods:

Let:
- `min_i = min_n x_i(n)`
- `max_i = max_n x_i(n)`

Then:
- `MinMax_i(n) = (x_i(n) - min_i) / (max_i - min_i)`

**No‑variation safeguard (as implemented in PoC):**
- If `max_i == min_i`, set `MinMax_i(n) = 0` for all neighborhoods.

### 1.5 Preference direction (general framework)
- **Higher‑is‑better (positive metrics):** `N_i(n) = MinMax_i(n)`
- **Lower‑is‑better (negative metrics; e.g., crime/noise/rent):** `N_i(n) = 1 - MinMax_i(n)`

> Note: the current PoC uses only **positive** metrics, except for **milieuschutz** (negative) in Real Estate Investors.

### 1.6 Weighted scoring (persona score)
For a persona `p`, the final neighborhood score is a weighted sum of normalized metrics:

- `Score(p,n) = Σ_i [ w_{p,i} * N_i(n) ]`

with the constraint:
- `Σ_i w_{p,i} = 1.0`

### 1.7 Ranking
For each persona `p`, neighborhoods are ranked by sorting `Score(p,n)` in **descending** order.

---

## 2) Applied Example (PoC: Economic Actors)

The PoC notebook computes neighborhood scores for three personas using **positive** metrics
(and a single negative metric for **milieuschutz** in Real Estate Investors).

### 2.1 Raw signals & engineering (per neighborhood `n`)
**Area denominator:** `A(n)` in **km²** from `neighborhoods.geometry` (EPSG:25833).

#### Business Professionals (economic hubs, infrastructure, connectivity)
- **Exhibition centers density**
  - `c_exhibition(n) = COUNT(*)` from `berlin_source_data.exhibition_centers`
  - `dens_exhibition_per_km2(n) = c_exhibition(n) / A(n)`

- **Business venues combined metric (economic hubs)**
  - `venues_density(n) = COUNT(*) / A(n)`
  - `venues_diversity(n) = COUNT(DISTINCT category) / COUNT(*)`
  - `venues_combined(n) = 0.7·MinMax(venues_density) + 0.3·MinMax(venues_diversity)`

- **Parking supply density (infrastructure)**
  - `raw_parking_supply(n) = SUM(parking_spaces.capacity)` if `capacity` exists, otherwise `COUNT(*)`
  - `parking_density(n) = raw_parking_supply(n) / A(n)`

- **Connectivity composite**
  - `bp_connectivity = 0.35·norm_ubahn + 0.25·norm_sbahn + 0.20·tram_norm + 0.20·bus_norm`

#### Real Estate Investors (district‑level signals joined to neighborhoods)
- **Land value (district‑level)**
  - `median(standard_land_value_per_sqm)` from `berlin_statistics.land_prices` using latest year
- **Rent potential (district‑level)**
  - `median(median_net_rent_per_m2)` from `berlin_statistics.rent_stats_per_neighborhood` using latest year
- **Regulation (district‑level, negative)**
  - `% district area under Milieuschutz = SUM(area_ha)/100 / raw_district_area_km2`

#### Small Business Owners (foot traffic, accessibility, competition density)
- **Foot‑traffic proxy**
  - `venues_combined(n) = 0.7·MinMax(venues_density) + 0.3·MinMax(venues_diversity)`
- **Accessibility (transit composite)**
  - `transit_accessibility = 0.40·norm_ubahn + 0.25·norm_sbahn + 0.20·tram_norm + 0.15·bus_norm`
- **Competition density (negative)**
  - `competition = MinMax(venues_density)` with **negative** direction
- **Parking supply density (optional)**
  - `parking_density(n) = raw_parking_supply(n) / A(n)`

### 2.2 Normalization
Each metric is Min–Max normalized across all neighborhoods. All metrics are **higher‑is‑better**,
except **milieuschutz** and **competition density** (negative direction).

### 2.3 Weighted score (PoC weights sum to 1.0)
- **Business Professionals**
  - `Score = 0.30·norm_exhibition + 0.30·venues_combined_norm + 0.20·norm_parking_density + 0.20·norm_bp_connectivity`

- **Real Estate Investors**
  - `Score = 0.40·norm_land_value + 0.40·norm_rent_median + 0.20·norm_milieuschutz`
  - `norm_milieuschutz` uses **negative** direction

- **Small Business Owners**
  - `Score = 0.40·venues_combined_norm + 0.40·norm_transit_accessibility + 0.15·norm_competition + 0.05·norm_parking_density`

---

## 3) Technical Mapping Tables (PoC)

### Business Professionals — Technical Mapping (PoC)

| Data Layer (Table) | Column / Filter | Metric Logic | Weight |
|---|---|---|---:|
| berlin_source_data.exhibition_centers | (none) | Density: `COUNT(*)/A(n)` | 0.30 |
| berlin_source_data.venues | (none) | Economic hubs: `0.7*density + 0.3*diversity` | 0.30 |
| berlin_source_data.parking_spaces | `capacity` if exists else `COUNT(*)` | Infrastructure: `SUM(capacity)/A(n)` else `COUNT(*)/A(n)` | 0.20 |
| berlin_source_data.ubahn + sbahn + tram_stops + bus_stops | (none) | Connectivity (0.35·U‑Bahn + 0.25·S‑Bahn + 0.20·Tram + 0.20·Bus) | 0.20 |

### Small Business Owners — Technical Mapping (PoC)

| Data Layer (Table) | Column / Filter | Metric Logic | Weight |
|---|---|---|---:|
| berlin_source_data.venues | (none) | Foot‑traffic proxy: `0.7*density + 0.3*diversity` | 0.40 |
| berlin_source_data.ubahn + sbahn + tram_stops + bus_stops | (none) | Transit accessibility (0.40·U‑Bahn + 0.25·S‑Bahn + 0.20·Tram + 0.15·Bus) | 0.40 |
| berlin_source_data.venues | (none) | Competition density (negative) | 0.15 |
| berlin_source_data.parking_spaces | `capacity` if exists else `COUNT(*)` | Density: `SUM(capacity)/A(n)` else `COUNT(*)/A(n)` | 0.05 |
| berlin_source_data.parks | (none) | Count: `COUNT(*)` (optional) | 0.00 |
| berlin_source_data.museums | (none) | Count: `COUNT(*)` (optional) | 0.00 |

### Real Estate Investors — Technical Mapping (PoC)

| Data Layer (Table) | Column / Filter | Metric Logic | Weight |
|---|---|---|---:|
| berlin_statistics.land_prices | `standard_land_value_per_sqm`, `year = MAX(year)` | Median land value €/m² (district‑level) | 0.40 |
| berlin_statistics.rent_stats_per_neighborhood | `median_net_rent_per_m2`, `year = MAX(year)` | Median rent €/m² (district‑level) | 0.40 |
| berlin_source_data.milieuschutz_protection_zones | `area_ha` summed by district | % of district area under Milieuschutz (negative) | 0.20 |
| berlin_source_data.parks | (none) | Count: `COUNT(*)` (optional) | 0.00 |
| berlin_source_data.schools | (none) | Count: `COUNT(*)` (optional) | 0.00 |

> **Why district‑level?** These sources are only available or reliable at district grain (e.g., land prices and rent stats are published per district), so the signals are joined to neighborhoods.

> **Note:** `area_ha` is in **hectares**. It is converted to **km²** via `SUM(area_ha) / 100.0` before computing the % of district area.

> **Area definition (PoC):** `A(n)` is in **km²** from `neighborhoods.geometry` using EPSG:25833.

---

## 4) Naming, assumptions, and edge cases

### 4.1 Naming (consensus)

This naming is a consensus across the team to keep variables consistent and machine‑parsable.

- Engineered densities: `*_density`
  Example: `dens_exhibition_per_km2`
- Normalized metrics: `*_norm`
  Example: `dens_venues_per_km2_norm`
- Persona score: `*_score`
  Example: `score_business_professionals`

### 4.2 Data handling assumptions (PoC)
- Missing joined metric values are treated as 0 (via `COALESCE` in SQL or fill in pandas).
- All neighborhoods have a valid `A(n) > 0` in km².

### 4.3 Implemented edge cases
- Min–Max: if `max == min`, normalized values are set to 0 for all neighborhoods.
- Parking capacity: if `capacity` column is absent, fallback to `COUNT(*)`.
