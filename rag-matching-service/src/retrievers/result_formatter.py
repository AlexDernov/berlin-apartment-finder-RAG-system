"""
Result formatting and deduplication for Elasticsearch responses.
Handles the transformation of raw Elasticsearch hits into clean, structured API responses
with proper deduplication of apartment listings.
"""
from typing import Dict, Any, List, Set


class ResultFormatter:
    """
    Formats Elasticsearch search results into a clean, de-duplicated list of apartments.
    """

    def format_results(self, res: Dict[str, Any], k: int) -> List[Dict[str, Any]]:
        """
        Convert Elasticsearch hits into a clean, de-duplicated list of apartments.

        Args:
            res: Elasticsearch response dictionary
            k: Maximum number of results to return

        Returns:
            List[Dict[str, Any]]: List of formatted apartment results
        """

        # Safely extract hits from response (handle potential missing keys)
        hits = res.get("hits", {}).get("hits", [])
        results: List[Dict[str, Any]] = []
        seen_apartment_ids: Set[str] = set()

        for hit in hits:
            # Safely get source document
            src = hit.get("_source", {})
            apartment_id = src.get("apartment_id")

            # Skip if no apartment_id (shouldn't happen, but safety check)
            if not apartment_id:
                continue

            # Prevent duplicate apartments from multiple chunks
            if apartment_id in seen_apartment_ids:
                continue

            seen_apartment_ids.add(apartment_id)

            # Build formatted result with safe field access
            results.append({
                "apartment_id": apartment_id,
                "chunk_id": src.get("chunk_id"),
                "text": src.get("text"),
                "score": hit.get("_score", 0.0),
                "price": src.get("price"),
                "rooms": src.get("rooms"),
                "floor": src.get("floor"),
                "size": src.get("size"),
                "apt_type": src.get("apt_type"),
                "district": src.get("district"),
                "neighborhood": src.get("neighborhood"),
                "district_features": src.get("district_features", []),
                "geo": src.get("geo"),
            })
        # Limit results to requested number
        return results[:k]
