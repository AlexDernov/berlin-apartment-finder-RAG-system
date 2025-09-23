import pandas as pd
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass


@dataclass
class ParsedInput:
    """Container for parsed user input results"""
    listing_filters: List[Dict[str, Any]]  # For filtering listings
    district_features: List[Dict[str, Any]]  # For district level features
    invalid_district_features: List[Dict[str, Any]]
    district_parameters: List[str]  # For column extraction/merging


class InputParser:
    """
    Class to parse user inputs into listing filters and district features
    """

    def __init__(self, listings_df: pd.DataFrame, district_df: pd.DataFrame):
        """
        Initialize parser with dataframes for validation
        """
        self.listings_df = listings_df
        self.district_df = district_df
        self.listing_columns = set(listings_df.columns)
        self.district_columns = set(district_df.columns)

        print(f"InputParser initialized:")
        print(f"  Listing columns: {len(self.listing_columns)}")
        print(f"  District columns: {len(self.district_columns)}")

    def parse_user_inputs(self, user_inputs: List[Dict[str, Any]]) -> ParsedInput:
        """
        Main parsing method - orchestrates the full parsing workflow
        """
        print(f"\n=== PARSING {len(user_inputs)} USER INPUTS ===")

        # Step 1: Separate by granularity
        district_features_raw, listing_filters = self._parse_by_granularity(user_inputs)

        # Step 2: Validate district features
        district_features, invalid_district_features = self._validate_district_features(district_features_raw)

        # Step 3: Extract district parameters for merging
        district_parameters = self._extract_district_parameters(district_features)

        result = ParsedInput(
            listing_filters=listing_filters,
            district_features=district_features,
            invalid_district_features=invalid_district_features,
            district_parameters=district_parameters
        )

        self._print_parsing_summary(result)
        return result

    def _parse_by_granularity(self, user_inputs: List[Dict[str, Any]]) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Parse inputs into district-level features and listing-level filters"""

        district_features = []
        listing_filters = []

        print("Parsing by granularity:")

        for input_item in user_inputs:
            parameter = input_item['parameter']
            value = input_item['value']

            # Check conditions for district-level vs listing-level
            is_district_level = False
            reason = ""

            # Condition 1: Parameter not in listings columns
            if parameter not in self.listing_columns:
                is_district_level = True
                reason = "parameter not in listings table"

            # Condition 2: Value is None (regardless of column existence)
            elif value is None or value == '':
                is_district_level = True
                reason = "value is None"

            if is_district_level:
                # Save complete user input for district features
                district_features.append(input_item.copy())
                print(
                    f"  District-level: {parameter} (value={value}, priority={input_item.get('priority', 'N/A')}, {reason})")
            else:
                # Listing-level: parameter exists in columns AND value is not None
                # Apply default rules for missing operator/priority
                if not input_item.get('operator'):
                  input_item['operator'] = '<='
                if not input_item.get('priority'):
                  input_item['priority'] = 99
                listing_filters.append(input_item)
                print(f"  Listing-level: {parameter} = {value} (priority {input_item['priority']})")

        return district_features, listing_filters

    def _validate_district_features(self, district_features_raw: List[Dict[str, Any]]) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Validate district features against available district columns"""

        if not district_features_raw:
            return [], []

        district_features = []
        invalid_district_features = []

        print("\nValidating district features:")

        for feature_dict in district_features_raw:
            parameter = feature_dict['parameter']

            if parameter in self.district_columns:
                district_features.append(feature_dict)
                print(f"  ✓ Valid: {parameter}")
            else:
                invalid_district_features.append(feature_dict)
                print(f"  ✗ Invalid: {parameter} (not in district dataframe)")

        return district_features, invalid_district_features

    def _extract_district_parameters(self, district_features: List[Dict[str, Any]]) -> List[str]:
        """Extract parameter names from district features"""

        if not district_features:
            return []

        parameters = [feature['parameter'] for feature in district_features]
        print(f"District parameters for merging: {parameters}")

        return parameters

    def _print_parsing_summary(self, result: ParsedInput):
        """Print summary of parsing results"""

        print(f"\n=== PARSING SUMMARY ===")
        print(f"Listing filters: {len(result.listing_filters)}")
        for i, lf in enumerate(result.listing_filters, 1):
            print(f"  {i}. {lf['parameter']} {lf['operator']} {lf['value']} (priority {lf['priority']})")

        print(f"District features: {len(result.district_features)}")
        for df in result.district_features:
            print(f"  - {df['parameter']}: priority={df.get('priority', 'N/A')}, value={df.get('value', 'N/A')}")

        if result.invalid_district_features:
            print(f"Invalid district features: {len(result.invalid_district_features)}")
            for idf in result.invalid_district_features:
                print(f"  - {idf['parameter']}")

        print(f"District parameters for merging: {result.district_parameters}")


