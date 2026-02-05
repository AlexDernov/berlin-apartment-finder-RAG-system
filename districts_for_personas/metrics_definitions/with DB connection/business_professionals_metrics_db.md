# Business Professionals — Metrics with DB Connection

Notebook: `districts_for_personas/metrics_definitions/with DB connection/business_professionals_metrics_db.ipynb`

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
- `berlin_source_data.exhibition_centers`
- `berlin_source_data.venues`
- `berlin_source_data.ubahn`
- `berlin_source_data.sbahn`
- `berlin_source_data.tram_stops`
- `berlin_source_data.bus_stops`
- `berlin_source_data.parking_spaces`

## Business Professionals — Metric Logic
- Exhibition density (economic hubs)
- Venues density + diversity (70/30)
- Parking supply density
- Connectivity: 0.35 U‑Bahn, 0.25 S‑Bahn, 0.20 Tram, 0.20 Bus

## Metric Specification

| Metric Name | Description | Aggregation Type | Spatial Logic | Units | Notes |
|---|---|---|---|---|---|
| `raw_exhibition_count` | Number of exhibition centers in the neighborhood | Count | Within neighborhood boundary | count | Source: `berlin_source_data.exhibition_centers` |
| `dens_exhibition_per_km2` | Exhibition centers density | Count ÷ Area | Within neighborhood boundary | count/km² | `raw_exhibition_count / area_km2` |
| `raw_venues_count` | Number of venues in the neighborhood | Count | Within neighborhood boundary | count | Source: `berlin_source_data.venues` |
| `raw_venues_categories_count` | Distinct venue categories in neighborhood | Count distinct | Within neighborhood boundary | count | Uses `category` column |
| `dens_venues_per_km2` | Venue density | Count ÷ Area | Within neighborhood boundary | count/km² | `raw_venues_count / area_km2` |
| `ratio_venues_diversity` | Venue diversity ratio | Ratio | Within neighborhood boundary | ratio | `raw_venues_categories_count / raw_venues_count` (0 if count=0) |
| `norm_venues_combined` | Economic hubs proxy | Weighted composite | Within neighborhood boundary | normalized | `0.7*norm(density) + 0.3*norm(diversity)` |
| `raw_parking_supply` | Parking supply (capacity or count) | Sum/Count | Within neighborhood boundary | spaces or count | Uses `capacity` if exists, else `COUNT(*)` |
| `dens_parking_supply_per_km2` | Parking supply density | Sum/Count ÷ Area | Within neighborhood boundary | spaces/km² or count/km² | `raw_parking_supply / area_km2` |
| `ubahn_count` | U‑Bahn stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.ubahn` |
| `sbahn_count` | S‑Bahn stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.sbahn` |
| `tram_stops_count` | Tram stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.tram_stops` |
| `bus_stops_count` | Bus stops count | Count | Within neighborhood boundary | count | Source: `berlin_source_data.bus_stops` |
| `bp_connectivity_score` | Transit connectivity (Business Professionals) | Weighted composite | Within neighborhood boundary | normalized | `0.35*norm(ubahn) + 0.25*norm(sbahn) + 0.20*norm(tram) + 0.20*norm(bus)` |

## Calculation Logic
- **Exhibition density**: `raw_exhibition_count / area_km2`
- **Venue density**: `raw_venues_count / area_km2`
- **Venue diversity**: `raw_venues_categories_count / raw_venues_count` (0 if no venues)
- **Economic hubs proxy**: `0.7 * norm(density) + 0.3 * norm(diversity)`
- **Parking density**: `raw_parking_supply / area_km2`
- **Connectivity**: `0.35*norm(ubahn) + 0.25*norm(sbahn) + 0.20*norm(tram) + 0.20*norm(bus)`

**Score (PoC weights)**
```
score_business_professionals =
    0.30 * norm_exhibition +
    0.30 * norm_venues_combined +
    0.20 * norm_parking_density +
    0.20 * bp_connectivity_score
```

## Output
- Table of neighborhood scores.
- Horizontal bar chart (Top 10) with % labels and % x‑axis.
