"""
Query parser for extracting structured filters from natural language queries.
"""
import re
from typing import Dict, Any, List, Optional

from .apartment_type_detector import ApartmentTypeDetector


class QueryParser:
    """
    Parses natural language queries to extract structured filters.

    Extracts:
        - District / neighborhood
        - Number of rooms
        - Price constraints
        - Size constraints
        - First tenant flag
        - Apartment type
    """

    def __init__(
        self,
        berlin_neighborhoods: List[str],
        berlin_districts: Dict[str, str],
        apartment_type_detector: ApartmentTypeDetector
    ):
        """
        Initialize the QueryParser.

        Args:
            berlin_neighborhoods: List of Berlin neighborhood names
            berlin_districts: Mapping of district keys to display names
            apartment_type_detector: Detector for apartment types
        """
        self.berlin_neighborhoods = berlin_neighborhoods
        self.berlin_districts = berlin_districts
        self.apartment_type_detector = apartment_type_detector

    def parse_query_for_filters(self, query: str) -> Dict[str, Any]:
        """
        Extract structured filters and semantic features from a user query.

        Handles:
            - District / neighborhood recognition
            - Rooms, price, size
            - Apartment type
            - First tenant
        """
        filters: Dict[str, Any] = {}
        ql = query.lower()

        # -------------------------
        # 1️⃣ LOCATION DETECTION
        # -------------------------
        self._detect_location(ql, filters)

        # -------------------------
        # 2️⃣ ROOMS / PRICE / SIZE
        # -------------------------
        self._extract_numeric_filters(ql, filters)

        # -------------------------
        # 3️⃣ APARTMENT TYPE DETECTION
        # -------------------------
        apt_type_result = self.apartment_type_detector.parse_apartment_type(
            query)
        if apt_type_result:
            filters.update(apt_type_result)
            print(f"✓ Apartment type: {apt_type_result['apt_type']}")

        # -------------------------
        # 4️⃣ FIRST TENANT
        # -------------------------
        self._detect_first_tenant(ql, filters)

        return filters

    def _detect_location(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """Detect neighborhood or district mentions in the query."""
        neighborhood_matches = []
        district_matches = []

        # Detect neighborhoods
        for neighborhood in self.berlin_neighborhoods:
            pattern = r'\b' + re.escape(neighborhood) + r'\b'
            if re.search(pattern, query_lower):
                neighborhood_matches.append(neighborhood.title())
                print(f"✓ Exact neighborhood match: {neighborhood}")

        # Detect districts only if no neighborhood matched
        if not neighborhood_matches:
            for district_key, district_value in self.berlin_districts.items():
                pattern = r'\b' + re.escape(district_key) + r'\b'
                if re.search(pattern, query_lower):
                    district_matches.append(district_value)
                    print(f"✓ District matches: {district_matches}")

        # Build location filters
        if neighborhood_matches:
            primary = neighborhood_matches[0]
            filters["location_query"] = {
                "bool": {
                    "should": [
                        {"match_phrase": {"neighborhood": {
                            "query": primary, "boost": 5.0, "slop": 1}}},
                        {"term": {"neighborhood.keyword": {
                            "value": primary.title(), "boost": 4.0}}},
                        {"match": {"neighborhood": {"query": primary,
                                                    "boost": 3.0, "operator": "and"}}},
                    ],
                    "minimum_should_match": 1
                }
            }
        elif district_matches:
            primary = district_matches[0]
            filters["location_query"] = {
                "bool": {
                    "should": [
                        {"match_phrase": {"district": {
                            "query": primary, "boost": 5.0, "slop": 1}}},
                        {"term": {"district.keyword": {
                            "value": primary.title(), "boost": 4.0}}},
                        {"match": {"district": {"query": primary,
                                                "boost": 3.0, "operator": "and"}}},
                    ],
                    "minimum_should_match": 1
                }
            }

    def _extract_numeric_filters(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """Extract rooms, price, and size filters from the query."""
        # Rooms
        room_patterns = [
            r"(\d+)\s*[-\s]*room",
            r"(\d+)\s*[-\s]*bedroom",
            r"(\d+)\s*[-\s]*zimmer",
            r"(\d+)\s*[-\s]*rm",
        ]
        for pattern in room_patterns:
            if m := re.search(pattern, query_lower):
                filters["rooms"] = float(m.group(1))
                break

        # Price
        price_patterns = [
            r"under\s*\$?€?\s*(\d+)",
            r"up\s+to\s+\$?€?\s*(\d+)",
            r"max\s+\$?€?\s*(\d+)",
            r"bis\s+(\d+)",
            r"unter\s+(\d+)",
            r"<\s*(\d+)",
            r"under\s*(\d+)",
            r"max\.?\s*(\d+)",
            r"budget\s*(\d+)",
            r"(\d+)\s*euro",
            r"(\d+)\s*€",
            r"price under (\d+)",
            r"preis bis (\d+)",
        ]
        for pattern in price_patterns:
            if m := re.search(pattern, query_lower):
                filters["price__lte"] = float(m.group(1))
                break

        # Size
        if m := re.search(r"at\s+least\s+(\d+)\s*sqm", query_lower):
            filters["size__gte"] = float(m.group(1))
            print(f"✓ Size filter: >= {filters['size__gte']}")
        if m := re.search(r"up\s+to\s+(\d+)\s*sqm", query_lower):
            filters["size__lte"] = float(m.group(1))
            print(f"✓ Size filter: <= {filters['size__lte']}")
        if m := re.search(r"(\d+)\s*\+\s*sqm", query_lower):
            filters["size__gte"] = float(m.group(1))
            print(f"✓ Size filter: >= {filters['size__gte']}")
        if m := re.search(r"(\d+)\s*-\s*(\d+)\s*sqm", query_lower):
            filters["size__gte"] = float(m.group(1))
            filters["size__lte"] = float(m.group(2))
            print(
                f"✓ Size filter: {filters['size__gte']}-{filters['size__lte']} sqm")

    def _detect_first_tenant(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """Detect first tenant mentions in the query."""
        first_tenant_patterns = [
            "first tenant",
            "erstmieter",
            "erstbezug",
            "first occupancy",
            "new building",
            "neubau",
            "erstvermietung",
        ]
        for pattern in first_tenant_patterns:
            if pattern in query_lower:
                filters["first_tenant"] = "yes"
                print(f"✓ First tenant filter")
                break
