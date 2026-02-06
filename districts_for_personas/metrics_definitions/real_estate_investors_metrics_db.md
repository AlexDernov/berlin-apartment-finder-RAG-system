# Real Estate Investors — Metrics with DB Connection

Notebook: `districts_for_personas/metrics_definitions/with DB connection/real_estate_investors_metrics_db.ipynb`

---

## Purpose
Compute **district-level** signals and join them to neighborhoods.
This is necessary because core sources (land values, rent, Milieuschutz) are only available at district grain, so neighborhoods inherit the district signal.

## Requirements
- `.env` contains `DB_PASSWORD` (and optional `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_SSLMODE`).
- Postgres running and accessible.

## Assumptions
- Grain: neighborhood (one row per neighborhood) but **signals are district-level** and repeated per neighborhood.
- District area is computed in **km²** from district geometry (EPSG:25833 in the PoC).
- All inputs are normalized to 0–1 before weighting.

## Tables Used
- `berlin_source_data.neighborhoods`
- `berlin_source_data.districts`
- `berlin_source_data.milieuschutz_protection_zones`
- `berlin_statistics.land_prices`
- `berlin_statistics.rent_stats_per_neighborhood`

## Real Estate Investors — Metric Logic
- Median land value (€/m²) by district (latest year)
- Median rent (€/m²) by district (latest year)
- Milieuschutz area ratio (negative)

## Metric Specification

| Metric Name | Description | Aggregation Type | Spatial Logic | Units | Notes |
|---|---|---|---|---|---|
| `land_value_eur_m2_median` | Median standard land value per sqm | Median | District-level | EUR/m² | Source: `berlin_statistics.land_prices`, latest year |
| `rent_eur_m2_median` | Median net rent per sqm | Median | District-level | EUR/m² | Source: `berlin_statistics.rent_stats_per_neighborhood`, latest year |
| `milieuschutz_area_km2` | Total Milieuschutz area | Sum | District-level | km² | `sum(area_ha)/100` |
| `district_area_km2` | District area | Area | District geometry | km² | From `berlin_source_data.districts` |
| `ratio_milieuschutz_area` | Regulation intensity | Ratio | District-level | ratio | `milieuschutz_area_km2 / district_area_km2` (negative direction) |

## Calculation Logic
- **Land value (median)**: district median of `standard_land_value_per_sqm` (latest year)
- **Rent (median)**: district median of `median_net_rent_per_m2` (latest year)
- **Milieuschutz ratio (negative)**: `sum(area_ha)/100 / district_area_km2`
- **Neighborhood assignment**: district-level signals are replicated to neighborhoods

**Score (PoC weights)**
```
score_real_estate_investors =
    0.40 * norm_land_value +
    0.40 * norm_rent_median +
    0.20 * norm_milieuschutz
```

## Output
- Table of neighborhood scores (district signals repeated per neighborhood).
- Horizontal bar chart (Top 10 districts) with % labels and % x‑axis.
