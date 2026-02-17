"""
Result formatting and deduplication for Elasticsearch responses.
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
        hits = res["hits"]["hits"]
        results: List[Dict[str, Any]] = []
        seen_apartment_ids: Set[str] = set()

        for hit in hits:
            src = hit["_source"]
            apartment_id = src["apartment_id"]

            # Prevent duplicate apartments from multiple chunks
            if apartment_id in seen_apartment_ids:
                continue

            seen_apartment_ids.add(apartment_id)
            results.append({
                "apartment_id": apartment_id,
                "chunk_id": src.get("chunk_id"),
                "text": src.get("text"),
                "score": hit["_score"],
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

        return results[:k]
