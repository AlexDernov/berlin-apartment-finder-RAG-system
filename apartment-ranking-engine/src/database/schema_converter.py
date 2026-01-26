"""
src/database/schema_converter.py

Converts flat SQL-like rows from the long_term_listings table
into nested JSON-like documents suitable for Elasticsearch-style indexing.

Main entry point: convert_to_document(row_or_dict)
"""

from typing import Dict, Any, Union

import pandas as pd


# =============================================================================
# Helper functions – safe type conversion
# =============================================================================

def safe_str(val: Any, default: Any = None) -> str | None:
    """Convert value to clean string. Missing/empty → None"""
    if pd.isna(val) or val is None:
        return default
    s = str(val).strip()
    return s if s else default


def safe_num(
    val: Any,
    default: Any = None,
    as_int: bool = False,
    force_int_truncate: bool = False
) -> float | int | None:
    """
    Safe numeric conversion.
    - force_int_truncate + as_int → always int() (truncates decimals)
    - as_int without force → int() only if mathematically integer
    - otherwise → float
    """
    if pd.isna(val) or val is None:
        return default
    try:
        v = float(val)
        if force_int_truncate and as_int:
            return int(v)
        if as_int and v.is_integer():
            return int(v)
        return v
    except (ValueError, TypeError):
        return default


def safe_coord(val: Any) -> float | None:
    """Treat missing or exact 0 as unknown (prevents Null Island)"""
    if pd.isna(val) or val is None:
        return None
    try:
        v = float(val)
        return v if abs(v) > 1e-6 else None
    except (ValueError, TypeError):
        return None


def safe_floor(val: Any) -> float | None:
    """Keep negative floors (-1 = basement), return None if missing"""
    return safe_num(val, default=None, as_int=False)


# =============================================================================
# Core transformation function
# =============================================================================

def convert_to_document(row: Union[Dict[str, Any], pd.Series]) -> Dict[str, Any]:
    """
    Transform one flat row (pandas Series or dict) into nested document.
    
    Returns:
        Clean dict ready for JSON serialization / search indexing
    """
    # Convert Series to dict if needed
    if isinstance(row, pd.Series):
        row = row.to_dict()

    doc = {
        "id": safe_str(row.get("id")),

        "type": safe_str(row.get("type")),

        "price": safe_num(
            row.get("price_euro"),
            as_int=True,
            force_int_truncate=True
        ),

        "rooms": safe_num(row.get("number_of_rooms")),

        "area_m2": safe_num(row.get("surface_m2")),

        "floor": safe_floor(row.get("floor")),

        "location": {
            "street":        safe_str(row.get("street")),
            "house_number":  safe_str(row.get("house_number")),
            "neighborhood":  safe_str(row.get("neighborhood")),
            "district":      safe_str(row.get("district")),
            "postal_code":   safe_str(row.get("postal_code")),
            "city":          safe_str(row.get("city"), default="Berlin"),
        },

        "coordinates": (
            {
                "lat": safe_coord(row.get("latitude")),
                "lon": safe_coord(row.get("longitude")),
            }
            if safe_coord(row.get("latitude")) is not None and
               safe_coord(row.get("longitude")) is not None
            else None
        ),

        "url": safe_str(row.get("url")),
    }

    # Remove empty coordinates block for cleaner documents
    if doc.get("coordinates") is None:
        doc.pop("coordinates", None)

    return doc


# Optional: batch conversion helper (useful when you have many rows)
def convert_many(rows: list[Dict[str, Any] | pd.Series]) -> list[Dict[str, Any]]:
    """Convert a list of rows to list of documents"""
    return [convert_to_document(row) for row in rows]


if __name__ == "__main__":
    # Small self-test / demo when running the file directly
    print("schema_converter.py loaded successfully.")
    print("Example usage:")
    print("  from src.database.schema_converter import convert_to_document")
    print("  doc = convert_to_document(some_row_dict_or_series)")