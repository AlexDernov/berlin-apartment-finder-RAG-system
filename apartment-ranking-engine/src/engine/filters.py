"""
src/engine/filters.py

Hard / strict filtering utility for initial candidate retrieval.

Takes a list of processed listing documents (JSON-like dicts)
and a user request dictionary, and returns only those listings
that satisfy **all** the strict requirements.

Goal: Eliminate obviously unsuitable apartments before any scoring/ranking.
This is the "must-have" filter layer (equivalent to WHERE clause in SQL
or must clauses in Elasticsearch).

Supported filters in user_request (all optional):
    - min_price / max_price:        int/float
    - min_rooms / max_rooms:        float (supports 2.5, 3.0, etc.)
    - min_area / max_area:          float (surface_m2)
    - min_floor / max_floor:        float/int (supports -1 for basement)
    - city:                         str (exact match, case-insensitive)
    - district:                     str (exact match, case-insensitive)
    - neighborhood:                 str (exact match, case-insensitive)
    - type:                         str (exact match, case-insensitive)

NOTE: This module intentionally does not perform scoring, weighting,
      or preference ranking — only binary hard constraints.
      Future versions may support lists for OR-style location filtering
      (e.g. district: ["Mitte", "Prenzlauer Berg"]).
"""

from typing import List, Dict, Any


def _norm_str(value: Any) -> str | None:
    """Normalize string input: strip, lowercase, handle None."""
    if value is None:
        return None
    return str(value).strip().lower()


def _passes_hard_filters(doc: Dict[str, Any], user_request: Dict[str, Any]) -> bool:
    """
    Check if a single listing passes all active hard constraints.
    Returns True only if **every** required condition is satisfied.
    """
    # ── Price ───────────────────────────────────────────────────────────────
    price = doc.get("price")
    if (min_p := user_request.get("min_price")) is not None and (price is None or price < min_p):
        return False
    if (max_p := user_request.get("max_price")) is not None and (price is None or price > max_p):
        return False

    # ── Rooms ───────────────────────────────────────────────────────────────
    rooms = doc.get("rooms")
    if (min_r := user_request.get("min_rooms")) is not None and (rooms is None or rooms < min_r):
        return False
    if (max_r := user_request.get("max_rooms")) is not None and (rooms is None or rooms > max_r):
        return False

    # ── Area ────────────────────────────────────────────────────────────────
    area = doc.get("area_m2")
    if (min_a := user_request.get("min_area")) is not None and (area is None or area < min_a):
        return False
    if (max_a := user_request.get("max_area")) is not None and (area is None or area > max_a):
        return False

    # ── Floor ───────────────────────────────────────────────────────────────
    floor = doc.get("floor")
    if (min_f := user_request.get("min_floor")) is not None and (floor is None or floor < min_f):
        return False
    if (max_f := user_request.get("max_floor")) is not None and (floor is None or floor > max_f):
        return False

    # ── Location ────────────────────────────────────────────────────────────
    loc = doc.get("location", {})
    if (city := _norm_str(user_request.get("city"))) and _norm_str(loc.get("city")) != city:
        return False
    if (district := _norm_str(user_request.get("district"))) and _norm_str(loc.get("district")) != district:
        return False
    if (neigh := _norm_str(user_request.get("neighborhood"))) and _norm_str(loc.get("neighborhood")) != neigh:
        return False

    # ── Type ────────────────────────────────────────────────────────────────
    if (req_type := _norm_str(user_request.get("type"))) and _norm_str(doc.get("type")) != req_type:
        return False

    # All checks passed
    return True


def hard_filter(
    listings: List[Dict[str, Any]],
    user_request: Dict[str, Any]
) -> List[Dict[str, Any]]:
    """
    Return only listings that match **all** active hard constraints.
    """
    result = []

    for doc in listings:
        # Fail fast: if any active hard constraint fails, reject listing immediately
        if _passes_hard_filters(doc, user_request):
            result.append(doc)

    return result


# ── Self-test / demo ─────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json

    # Load sample (adjust path if running from different location)
    try:
        with open("data/processed/sample_listings.json", "r", encoding="utf-8") as f:
            sample_listings = json.load(f)
        print(f"Loaded {len(sample_listings)} sample listings")
    except FileNotFoundError:
        print("Sample file not found → using dummy data for demo.")
        sample_listings = [
            {"id": "A", "price": 1200, "rooms": 2.5, "area_m2": 65.0, "floor": 3, "type": "Wohnung",
             "location": {"city": "Berlin", "district": "Mitte"}},
            {"id": "B", "price": 1800, "rooms": 3.0, "area_m2": 85.0, "floor": -1, "type": "Maisonette",
             "location": {"city": "Berlin", "district": "Kreuzberg"}},
            {"id": "C", "price": 950, "rooms": 1.0, "area_m2": 38.0, "floor": 0, "type": "Studio",
             "location": {"city": "Berlin", "district": "Neukölln"}},
        ]

    # Example requests
    examples = [
        {"min_rooms": 2.5, "max_price": 1600, "city": "Berlin"},
        {"type": "Wohnung", "min_area": 60, "min_floor": 1},
        {"district": "Mitte", "max_rooms": 3.0},
        {"min_price": 2000, "min_rooms": 4},
        {"city": "  berlin  ", "min_rooms": 2.0},  # tests normalization
    ]

    for i, req in enumerate(examples, 1):
        filtered = hard_filter(sample_listings, req)
        print(f"\nExample {i}: {req}")
        print(f"→ {len(filtered)} / {len(sample_listings)} passed hard filters")
        if filtered:
            print("First match:", filtered[0].get("id"), filtered[0].get("type"),
                  f"€{filtered[0].get('price')}", f"{filtered[0].get('rooms')} rooms")