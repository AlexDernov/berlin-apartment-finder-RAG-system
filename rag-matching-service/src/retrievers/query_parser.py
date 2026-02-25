"""
Query parser for extracting structured filters from natural language queries.
This module handles the conversion of free-text user queries into structured
filter parameters for Elasticsearch retrieval.
"""
import re
from typing import Dict, Any, List, Optional

from .apartment_type_detector import ApartmentTypeDetector


class QueryParser:
    """
    Parses natural language queries to extract structured filters.

    The parser analyzes user queries (e.g., "2-room apartment in Mitte for max 1200€")
    and extracts structured filter parameters that can be used for database retrieval.

    Extracts:
        - District / neighborhood (e.g., "in Mitte", "near Kreuzberg")
        - Number of rooms (e.g., "2-room", "3 bedrooms")
        - Price constraints (e.g., "max 1200€", "under 1500")
        - Size constraints (e.g., "at least 60 sqm", "70-80 sqm")
        - First tenant flag (e.g., "first tenant", "Erstbezug")
        - Apartment type (e.g., "apartment", "loft", "penthouse")

    The extraction uses pattern matching and the ApartmentTypeDetector for
    semantic understanding of apartment types.
    """

    def __init__(
        self,
        berlin_neighborhoods: List[str],
        berlin_districts: Dict[str, str],
        apartment_type_detector: ApartmentTypeDetector
    ):
        """
        Initialize the QueryParser with location data and apartment type detector.

        Args:
            berlin_neighborhoods: List of Berlin neighborhood names for exact matching
            berlin_districts: Mapping of district keys (e.g., "mitte") to display names
            apartment_type_detector: Detector for identifying apartment types from text
        """
        self.berlin_neighborhoods = berlin_neighborhoods
        self.berlin_districts = berlin_districts
        self.apartment_type_detector = apartment_type_detector

        # Pre-compile regex patterns for better performance
        self._compile_patterns()

    def _compile_patterns(self) -> None:
        """
        Pre-compile regex patterns for better runtime performance.
        Patterns are compiled once during initialization.
        """
        # Room patterns (various languages and formats)
        self.room_patterns = [
            r"(\d+)\s*[-\s]*room",
            r"(\d+)\s*[-\s]*bedroom",
            r"(\d+)\s*[-\s]*zimmer",
            r"(\d+)\s*[-\s]*rm",
            r"(\d+)\s*[-\s]*zi\.?",
        ]

        # Price patterns (various formats and languages)
        self.price_patterns = [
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
            r"maximum (\d+)",
            r"höchstens (\d+)",
        ]

        # Size patterns
        self.size_patterns = {
            "min": r"at\s+least\s+(\d+)\s*sqm",
            "max": r"up\s+to\s+(\d+)\s*sqm",
            "min_alt": r"(\d+)\s*\+\s*sqm",  # Alternative min pattern
            "range": r"(\d+)\s*-\s*(\d+)\s*sqm",  # Range pattern (min-max)
        }

        # First tenant patterns (multiple languages)
        self.first_tenant_patterns = [
            "first tenant",
            "erstmieter",
            "erstbezug",
            "first occupancy",
            "new building",
            "neubau",
            "erstvermietung",
            "first rental",
            "new construction",
        ]

    def parse_query_for_filters(self, query: str) -> Dict[str, Any]:
        """
        Extract structured filters and semantic features from a user query.

        This is the main entry point for query parsing. It analyzes the input
        text and returns a dictionary of structured filters that can be used
        for database retrieval.

        Args:
            query: Natural language user query (e.g., "2-room apartment in Prenzlauer Berg for max 1200€")

        Returns:
            Dict[str, Any]: Dictionary of extracted filters with appropriate keys:
                - location_query: Elasticsearch location query structure
                - rooms: Number of rooms (float)
                - price__lte: Maximum price (float)
                - size__gte: Minimum size (float)
                - size__lte: Maximum size (float)
                - apt_type: Apartment type (str)
                - first_tenant: "yes" if first tenant requested

        Example:
            >>> parser.parse_query_for_filters("2-room apartment in Mitte for max 1200€")
            {
                'rooms': 2.0,
                'price__lte': 1200.0,
                'location_query': {...},
                'apt_type': 'apartment'
            }
        """
        filters: Dict[str, Any] = {}

        # Convert to lowercase for case-insensitive matching
        query_lower = query.lower()

        # ---------------------------------------------------------------------
        # STEP 1: LOCATION DETECTION
        # ---------------------------------------------------------------------
        # Detect neighborhoods and districts (most specific first)
        self._detect_location(query_lower, filters)

        # ---------------------------------------------------------------------
        # STEP 2: NUMERIC FILTER EXTRACTION
        # ---------------------------------------------------------------------
        # Extract rooms, price, and size constraints
        self._extract_rooms(query_lower, filters)
        self._extract_price(query_lower, filters)
        self._extract_size(query_lower, filters)

        # ---------------------------------------------------------------------
        # STEP 3: APARTMENT TYPE DETECTION
        # ---------------------------------------------------------------------
        # Use semantic detector for apartment types
        apt_type_result = self.apartment_type_detector.parse_apartment_type(
            query
        )
        if apt_type_result:
            filters.update(apt_type_result)
            print(f"✓ Apartment type detected: {apt_type_result['apt_type']}")

        # ---------------------------------------------------------------------
        # STEP 4: FIRST TENANT DETECTION
        # ---------------------------------------------------------------------
        # Check for first tenant / new building indicators
        self._detect_first_tenant(query_lower, filters)

        return filters

    def _detect_location(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """
        Detect neighborhood or district mentions in the query.

        Uses exact matching against known neighborhood and district lists.
        Neighborhood matches are preferred over district matches (more specific).

        Args:
            query_lower: Lowercase version of the user query
            filters: Filter dictionary to update with location query
        """
        neighborhood_matches: List[str] = []
        district_matches: List[str] = []

        # ---------------------------------------------------------------------
        # Step 1: Detect neighborhoods (most specific)
        # ---------------------------------------------------------------------
        for neighborhood in self.berlin_neighborhoods:
            # Use word boundary to avoid partial matches
            pattern = r'\b' + re.escape(neighborhood.lower()) + r'\b'
            if re.search(pattern, query_lower):
                neighborhood_matches.append(neighborhood.title())
                print(f"✓ Exact neighborhood match: {neighborhood}")

        # ---------------------------------------------------------------------
        # Step 2: Detect districts (only if no neighborhood found)
        # ---------------------------------------------------------------------
        if not neighborhood_matches:
            for district_key, district_value in self.berlin_districts.items():
                pattern = r'\b' + re.escape(district_key.lower()) + r'\b'
                if re.search(pattern, query_lower):
                    district_matches.append(district_value)
                    print(f"✓ District match: {district_value}")

        # ---------------------------------------------------------------------
        # Step 3: Build location query if matches found
        # ---------------------------------------------------------------------
        if neighborhood_matches:
            # Use the first matched neighborhood as primary
            primary = neighborhood_matches[0]
            filters["location_query"] = self._build_location_query(
                field="neighborhood",
                value=primary,
                boost_primary=5.0
            )
        elif district_matches:
            # Use the first matched district as primary
            primary = district_matches[0]
            filters["location_query"] = self._build_location_query(
                field="district",
                value=primary,
                boost_primary=5.0
            )

    def _build_location_query(self, field: str, value: str, boost_primary: float = 5.0) -> Dict[str, Any]:
        """
        Build an Elasticsearch location query with multiple matching strategies.

        Creates a bool query with SHOULD clauses for different matching approaches:
            - Phrase matching with slop (for flexibility)
            - Exact keyword matching (high precision)
            - Term matching (for recall)

        Args:
            field: The field to search in ("neighborhood" or "district")
            value: The location value to search for
            boost_primary: Boost factor for the primary match

        Returns:
            Dict[str, Any]: Elasticsearch bool query for location matching
        """
        return {
            "bool": {
                "should": [
                    # Phrase matching with slop for word order flexibility
                    {
                        "match_phrase": {
                            field: {
                                "query": value,
                                "boost": boost_primary,
                                "slop": 1  # Allow one word reordering
                            }
                        }
                    },
                    # Exact keyword match (highest precision)
                    {
                        "term": {
                            f"{field}.keyword": {
                                "value": value,
                                "boost": boost_primary * 0.8  # Slightly lower boost
                            }
                        }
                    },
                    # Regular match for broader recall
                    {
                        "match": {
                            field: {
                                "query": value,
                                "boost": boost_primary * 0.6,  # Lower boost
                                "operator": "and"  # Require all terms
                            }
                        }
                    },
                ],
                "minimum_should_match": 1  # At least one clause must match
            }
        }

    def _extract_rooms(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """
        Extract number of rooms from the query.

        Args:
            query_lower: Lowercase version of the user query
            filters: Filter dictionary to update with rooms
        """
        for pattern in self.room_patterns:
            match = re.search(pattern, query_lower)
            if match:
                try:
                    rooms = float(match.group(1))
                    filters["rooms"] = rooms
                    print(f"✓ Rooms detected: {rooms}")
                    break
                except (ValueError, IndexError):
                    continue

    def _extract_price(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """
        Extract price constraints (maximum price) from the query.

        Currently only extracts upper bound (price__lte). Could be extended
        for minimum price extraction in the future.

        Args:
            query_lower: Lowercase version of the user query
            filters: Filter dictionary to update with price constraints
        """
        for pattern in self.price_patterns:
            match = re.search(pattern, query_lower)
            if match:
                try:
                    price = float(match.group(1))
                    filters["price__lte"] = price
                    print(f"✓ Price max detected: {price}€")
                    break
                except (ValueError, IndexError):
                    continue

    def _extract_size(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """
        Extract size constraints (min, max, or range) from the query.

        Handles various size expressions:
            - Minimum size: "at least 60 sqm", "60+ sqm"
            - Maximum size: "up to 80 sqm"
            - Size range: "70-80 sqm"

        Args:
            query_lower: Lowercase version of the user query
            filters: Filter dictionary to update with size constraints
        """
        # Check for size range first (most specific)
        range_match = re.search(self.size_patterns["range"], query_lower)
        if range_match:
            try:
                min_size = float(range_match.group(1))
                max_size = float(range_match.group(2))
                filters["size__gte"] = min_size
                filters["size__lte"] = max_size
                print(f"✓ Size range detected: {min_size}-{max_size} sqm")
                return
            except (ValueError, IndexError):
                pass

        # Check for minimum size (at least X sqm)
        min_match = re.search(self.size_patterns["min"], query_lower)
        if min_match:
            try:
                min_size = float(min_match.group(1))
                filters["size__gte"] = min_size
                print(f"✓ Minimum size detected: >= {min_size} sqm")
                return
            except (ValueError, IndexError):
                pass

        # Check for alternative minimum pattern (X+ sqm)
        min_alt_match = re.search(self.size_patterns["min_alt"], query_lower)
        if min_alt_match:
            try:
                min_size = float(min_alt_match.group(1))
                filters["size__gte"] = min_size
                print(f"✓ Minimum size detected: >= {min_size} sqm")
                return
            except (ValueError, IndexError):
                pass

        # Check for maximum size (up to X sqm)
        max_match = re.search(self.size_patterns["max"], query_lower)
        if max_match:
            try:
                max_size = float(max_match.group(1))
                filters["size__lte"] = max_size
                print(f"✓ Maximum size detected: <= {max_size} sqm")
                return
            except (ValueError, IndexError):
                pass

    def _detect_first_tenant(self, query_lower: str, filters: Dict[str, Any]) -> None:
        """
        Detect first tenant / new building mentions in the query.

        Args:
            query_lower: Lowercase version of the user query
            filters: Filter dictionary to update with first tenant flag
        """
        for pattern in self.first_tenant_patterns:
            if pattern.lower() in query_lower:
                filters["first_tenant"] = "yes"
                print(f"✓ First tenant / new building detected")
                break
