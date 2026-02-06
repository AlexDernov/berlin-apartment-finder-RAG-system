# Small Business Owners — Metrics with DB Connection

Notebook: `districts_for_personas/metrics_definitions/with DB connection/small_business_owners_metrics_db.ipynb`

---

## Purpose
Compute **neighborhood-level** metrics and score using the local Postgres DB.

## Requirements
- `.env` contains `DB_PASSWORD` (and optional `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_SSLMODE`).
- Postgres running and accessible.

## Assumptions
- Grain: neighborhood (one row per neighborhood).
- Area A(n) is computed in **km²** from neighborhood geometry (EPSG:25833 in the PoC).
- All inputs are normalized to 0–1 before weighting.
- Counts are within neighborhood boundary (point-in-polygon).
- Parking supply uses `capacity` when available; otherwise `COUNT(*)`.

## Tables Used
- `berlin_source_data.neighborhoods`
- `berlin_source_data.venues`
- `berlin_source_data.ubahn`
- `berlin_source_data.sbahn`
- `berlin_source_data.tram_stops`
- `berlin_source_data.bus_stops`
- `berlin_source_data.parking_spaces`

## Small Business Owners — Metric Logic
- Foot‑traffic proxy: venues density + diversity (70/30)
- Transit accessibility: 0.40 U‑Bahn, 0.25 S‑Bahn, 0.20 Tram, 0.15 Bus
- Competition: venues density (negative direction)
- Parking density: optional

## Metric Specification

| Metric Name | Description | Aggregation Type | Spatial Logic | Units | Notes |
|---|---|---|---|---|---|
| `raw_venues_count` | Number of venues in the neighborhood | Count | Within neighborhood boundary | count | Source: `berlin_source_data.venues` |
| `raw_venues_categories_count` | Distinct venue categories in neighborhood | Count distinct | Within neighborhood boundary | count | Uses `category` column |
| `dens_venues_per_km2` | Venue density (foot‑traffic proxy) | Count ÷ Area | Within neighborhood boundary | count/km² | `raw_venues_count / area_km2` |
| `ratio_venues_diversity` | Venue diversity ratio | Ratio | Within neighborhood boundary | ratio | `raw_venues_categories_count / raw_venues_count` (0 if count=0) |
| `norm_venues_combined` | Foot‑traffic proxy | Weighted composite | Within neighborhood boundary | normalized | `0.7*norm(density) + 0.3*norm(diversity)` |
| `ubahn_count` | U‑Bahn stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.ubahn` |
| `sbahn_count` | S‑Bahn stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.sbahn` |
| `tram_stops_count` | Tram stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.tram_stops` |
| `bus_stops_count` | Bus stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.bus_stops` |
| `transit_accessibility_score` | Transit accessibility (SBO) | Weighted composite | Within neighborhood boundary | normalized | `0.40*norm(ubahn) + 0.25*norm(sbahn) + 0.20*norm(tram) + 0.15*norm(bus)` |
| `competition_density_neg` | Competition density (negative) | Count ÷ Area | Within neighborhood boundary | count/km² | Negative direction: `-norm(dens_venues_per_km2)` |
| `raw_parking_supply` | Parking supply (capacity or count) | Sum/Count | Within neighborhood boundary | spaces or count | Uses `capacity` if exists, else `COUNT(*)` |
| `dens_parking_supply_per_km2` | Parking supply density | Sum/Count ÷ Area | Within neighborhood boundary | spaces/km² or count/km² | `raw_parking_supply / area_km2` |

## Calculation Logic
- **Venue density**: `raw_venues_count / area_km2`
- **Venue diversity**: `raw_venues_categories_count / raw_venues_count` (0 if no venues)
- **Foot‑traffic proxy**: `0.7 * norm(density) + 0.3 * norm(diversity)`
- **Transit accessibility**: `0.40*norm(ubahn) + 0.25*norm(sbahn) + 0.20*norm(tram) + 0.15*norm(bus)`
- **Competition (negative)**: `norm(density, direction="negative")`
- **Parking density**: `raw_parking_supply / area_km2`

**Score (PoC weights)**
```
score_small_business_owners =
    0.40 * norm_venues_combined +
    0.40 * transit_accessibility_score +
    0.15 * competition_density_neg +
    0.05 * norm_parking_density
```

## Output
- Table of neighborhood scores.
- Horizontal bar chart (Top 10) with % labels and % x‑axis.
