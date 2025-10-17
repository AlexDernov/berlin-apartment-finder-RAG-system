#!/usr/bin/env python3
"""
content_score_v0.py
Lightweight, explainable content scorer for Berlin districts.

Usage:
  python content_score_v0.py --input path/to/district_features.csv --output ranked_districts.csv
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from pathlib import Path

# ---------------------------
# Config: Pillars & Weights
# ---------------------------

# Default weights sum to 1.0. Adjust to taste or persona.
DEFAULT_WEIGHTS = {
    "affordability": 0.22,
    "safety":        0.18,
    "green":         0.13,
    "schools":       0.13,
    "transit":       0.12,
    "space":         0.10,
    "vibrancy":      0.07,
    "tourism_calm":  0.05,
}

# Percentiles for winsorization & scaling (robust to outliers & future refreshes)
LOW_Q, HIGH_Q = 0.05, 0.95

def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    if num is None or den is None:
        # If both are None, return empty Series; if one is None, return NaNs of correct length
        if num is not None:
            return pd.Series([np.nan] * len(num), index=num.index)
        elif den is not None:
            return pd.Series([np.nan] * len(den), index=den.index)
        else:
            return pd.Series(dtype=float)
    den_safe = den.replace({0: np.nan})
    out = num / den_safe
    return out

def winsorize_series(s: pd.Series, low_q=LOW_Q, high_q=HIGH_Q) -> pd.Series:
    lo = s.quantile(low_q)
    hi = s.quantile(high_q)
    return s.clip(lower=lo, upper=hi)

def robust_minmax_scale(s: pd.Series, low_q=LOW_Q, high_q=HIGH_Q) -> pd.Series:
    lo = s.quantile(low_q)
    hi = s.quantile(high_q)
    if pd.isna(lo) or pd.isna(hi) or hi == lo:
        return pd.Series(0.5, index=s.index)  # neutral if no variance
    return (s.clip(lower=lo, upper=hi) - lo) / (hi - lo)

def normalize_pillar(pillar_raw: pd.Series, direction: str) -> pd.Series:
    # Winsorize then scale
    w = winsorize_series(pillar_raw)
    z = robust_minmax_scale(w)
    if direction == "down":  # lower is better → invert so that higher is always better
        z = 1 - z
    return z.fillna(0.5)  # neutral where missing

def engineer_pillars(df: pd.DataFrame) -> pd.DataFrame:
    # Affordability: prefer lower rent. Use latest_mean_net_rent_sqm if available
    # else approximate from median price and avg surface (price per sqm proxy).
    price_per_sqm_proxy = _safe_div(df.get("median_long_term_listings_price"), df.get("avg_long_term_listings_surface_sqm"))
    affordability_raw = df.get("latest_mean_net_rent_sqm")
    if affordability_raw is None or affordability_raw.isna().all():
        affordability_raw = price_per_sqm_proxy
    else:
        # Where latest_mean_net_rent_sqm is missing, backfill with proxy
        affordability_raw = affordability_raw.fillna(price_per_sqm_proxy)

    # Safety: lower crime frequency is better
    safety_raw = df.get("avg_crime_frequency_100k")

    # Green: park area per person
    green_raw = _safe_div(df.get("total_parks_area_sqm"), df.get("latest_population_count"))

    # Schools: combine schools per capita & inverse of students_per_teacher_ratio
    schools_per_capita = _safe_div(df.get("schools_count"), df.get("latest_population_count"))
    inv_students_teacher = None
    if "students_per_teacher_ratio" in df.columns:
        # Lower ratio is better → invert so higher is better before normalization
        with np.errstate(divide='ignore', invalid='ignore'):
            inv_students_teacher = 1.0 / df["students_per_teacher_ratio"].replace({0: np.nan})
    # Average the available parts
    if inv_students_teacher is not None:
        schools_raw = pd.concat([schools_per_capita, inv_students_teacher], axis=1).mean(axis=1, skipna=True)
    else:
        schools_raw = schools_per_capita

    # Transit: stop density per ha; fallback to U-Bahn stations per area if missing
    transit_raw = df.get("transport_stop_density_per_ha")
    if transit_raw is None or transit_raw.isna().all():
        area = df.get("latest_total_area_ha") if "latest_total_area_ha" in df.columns else df.get("latest_area_ha")
        transit_raw = _safe_div(df.get("ubahn_stations_count"), area)

    # Space: bigger avg surface is better
    space_raw = df.get("avg_long_term_listings_surface_sqm")

    # Vibrancy: venues per 10k inhabitants (clip later via winsorization)
    vibrancy_raw = df.get("venues_per_10000_inhabitants")

    # Tourism calm: lower is better
    tourism_calm_raw = df.get("tourist_coefficient")

    pillars = pd.DataFrame({
        "affordability_raw": affordability_raw,
        "safety_raw":        safety_raw,
        "green_raw":         green_raw,
        "schools_raw":       schools_raw,
        "transit_raw":       transit_raw,
        "space_raw":         space_raw,
        "vibrancy_raw":      vibrancy_raw,
        "tourism_calm_raw":  tourism_calm_raw,
    }, index=df.index)

    return pillars

def compute_scores(df: pd.DataFrame, weights: Dict[str, float] = None) -> pd.DataFrame:
    if weights is None:
        weights = DEFAULT_WEIGHTS

    pillars = engineer_pillars(df)

    # Normalize each pillar to 0..1 (higher always better)
    norm = pd.DataFrame(index=df.index)
    norm["affordability"] = normalize_pillar(pillars["affordability_raw"], "down")
    norm["safety"]        = normalize_pillar(pillars["safety_raw"], "down")
    norm["green"]         = normalize_pillar(pillars["green_raw"], "up")
    norm["schools"]       = normalize_pillar(pillars["schools_raw"], "up")
    norm["transit"]       = normalize_pillar(pillars["transit_raw"], "up")
    norm["space"]         = normalize_pillar(pillars["space_raw"], "up")
    norm["vibrancy"]      = normalize_pillar(pillars["vibrancy_raw"], "up")
    norm["tourism_calm"]  = normalize_pillar(pillars["tourism_calm_raw"], "down")

    # Weighted sum score
    score = sum(norm[k] * w for k, w in weights.items())
    # Per-pillar contributions (centered at 0.5 → neutrality)
    contrib = pd.DataFrame({f"{k}_contrib": weights[k] * (norm[k] - 0.5) for k in weights}, index=df.index)

    out = pd.DataFrame({
        "district_id": df.get("district_id", pd.Series(index=df.index, dtype=object)),
        "district":    df.get("district", pd.Series(index=df.index, dtype=object)),
        "score":       score,
    })
    out = pd.concat([out, contrib, norm.add_suffix("_norm")], axis=1)
    out["rank"] = out["score"].rank(method="dense", ascending=False).astype(int)
    out = out.sort_values(["score"], ascending=False).reset_index(drop=True)
    return out

def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Path to district_features CSV")
    ap.add_argument("--output", required=True, help="Path to write ranked CSV")
    args = ap.parse_args()

    df = pd.read_csv(args.input)
    # Attempt to coerce numerics where possible
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="ignore")

    ranked = compute_scores(df)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    ranked.to_csv(args.output, index=False)
    print(f"Wrote ranked output to: {args.output}")
    # Show quick preview
    print(ranked.head(10).to_string(index=False))

if __name__ == "__main__":
    main()
