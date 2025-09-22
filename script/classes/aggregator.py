import pandas as pd
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass


@dataclass
class AggregationResult:
    """Result of district aggregation"""
    aggregated_df: pd.DataFrame  #user_df
    district_count: int
    listing_count: int
    user_parameters: Set[str]
    aggregation_columns: List[str]

    @property
    def summary(self) -> str:
        """Get a summary of the aggregation result"""
        return (f"Aggregation Summary:\n"
                f"  Original listings: {self.listing_count}\n"
                f"  Districts: {self.district_count}\n"
                f"  User parameters tracked: {len(self.user_parameters)}\n"
                f"  Total columns: {len(self.aggregation_columns)}")


class DistrictAggregator:
    """
    Aggregates listing data to district level with configurable metrics
    """

    def __init__(self,
                 base_metrics: Optional[Dict[str, List[str]]] = None,
                 decimal_places: int = 2):
        """
        Initialize DistrictAggregator

        Args:
            base_metrics: Base columns and their aggregation functions
                         Default: listing_id (count), price_euro (mean, median),
                         number_of_rooms (mean), surface_m2 (mean)
            decimal_places: Number of decimal places for rounding
        """
        self.base_metrics = base_metrics or {
            'listing_id': ['count'],
            'price_euro': ['mean'],
            'number_of_rooms': ['mean'],
            'surface_m2': ['mean']
        }
        self.decimal_places = decimal_places

    def aggregate_listings(self,
                           filtered_df: pd.DataFrame,
                           original_filters: List[Dict[str, Any]],
                           verbose: bool = True) -> AggregationResult:
        """
        Aggregate listings to district level including all user filter columns

        Args:
            filtered_df: DataFrame with filtered listings
            original_filters: Original filter list to extract user parameters
            verbose: Whether to print progress

        Returns:
            AggregationResult with aggregated DataFrame and metadata
        """
        if len(filtered_df) == 0:
            if verbose:
                print("No listings to aggregate")
            return AggregationResult(
                aggregated_df=pd.DataFrame(),
                district_count=0,
                listing_count=0,
                user_parameters=set(),
                aggregation_columns=[]
            )

        listing_count = len(filtered_df)
        if verbose:
            print(f"Aggregating {listing_count} listings to district level")

        # Build aggregation dictionary
        agg_dict = self._build_aggregation_dict(filtered_df, original_filters, verbose)
        user_parameters = self._extract_user_parameters(original_filters, filtered_df)

        if verbose:
            print(f"Final aggregation columns: {list(agg_dict.keys())}")

        try:
            # Perform aggregation
            district_agg = (
                filtered_df.groupby('district_id')
                .agg(**agg_dict)
                .round(self.decimal_places)
                .reset_index()
            )

            district_count = len(district_agg)
            if verbose:
                print(f"Aggregated to {district_count} districts")

            return AggregationResult(
                aggregated_df=district_agg,
                district_count=district_count,
                listing_count=listing_count,
                user_parameters=user_parameters,
                aggregation_columns=list(district_agg.columns)
            )

        except Exception as e:
            if verbose:
                print(f"Error during aggregation: {e}")
            return AggregationResult(
                aggregated_df=pd.DataFrame(),
                district_count=0,
                listing_count=listing_count,
                user_parameters=user_parameters,
                aggregation_columns=[]
            )

    def merge_district_features(self,
                                district_agg: pd.DataFrame,
                                district_df: pd.DataFrame,
                                district_params: List[str],
                                verbose: bool = True) -> pd.DataFrame:
        """
        Extract district columns and merge with aggregated listings

        Args:
            district_agg: Aggregated district data
            district_df: Original district DataFrame
            district_params: List of district parameters to include
            verbose: Whether to print progress

        Returns:
            Merged DataFrame with district features
        """
        if not district_params or district_agg.empty:
            if verbose:
                print("No district parameters to merge or no aggregated data")
            return district_agg

        # Extract district features
        columns_to_extract = ['district_id'] + district_params
        available_columns = [col for col in columns_to_extract if col in district_df.columns]

        if len(available_columns) <= 1:  # Only district_id
            if verbose:
                print("No valid district columns found to merge")
            return district_agg

        if verbose:
            print(f"Extracting district columns: {available_columns}")

        district_features = district_df[available_columns].copy()

        # Merge with aggregated data
        merged_df = district_agg.merge(district_features, on='district_id', how='left')

        if verbose:
            print(f"Merged dataframe: {len(merged_df)} districts with {len(merged_df.columns)} columns")

        return merged_df

    def aggregate_and_merge(self,
                            filtered_df: pd.DataFrame,
                            district_df: pd.DataFrame,
                            original_filters: List[Dict[str, Any]],
                            district_params: Optional[List[str]] = None,
                            verbose: bool = True) -> Tuple[pd.DataFrame, AggregationResult]:
        """
        Complete pipeline: aggregate listings and merge with district features

        Args:
            filtered_df: DataFrame with filtered listings
            district_df: Original district DataFrame
            original_filters: Original filter list
            district_params: District parameters to include
            verbose: Whether to print progress

        Returns:
            Tuple of (final merged DataFrame, aggregation result)
        """
        # Step 1: Aggregate listings
        agg_result = self.aggregate_listings(filtered_df, original_filters, verbose)

        if agg_result.aggregated_df.empty:
            return pd.DataFrame(), agg_result

        # Step 2: Merge district features if provided
        if district_params:
            final_df = self.merge_district_features(
                agg_result.aggregated_df,
                district_df,
                district_params,
                verbose
            )
        else:
            final_df = agg_result.aggregated_df

        return final_df, agg_result

    def _build_aggregation_dict(self,
                                filtered_df: pd.DataFrame,
                                original_filters: List[Dict[str, Any]],
                                verbose: bool) -> Dict[str, Tuple[str, str]]:
        """
        Build the aggregation dictionary based on base metrics and user parameters

        Args:
            filtered_df: DataFrame to aggregate
            original_filters: Original filters to extract parameters from
            verbose: Whether to print progress

        Returns:
            Dictionary mapping output column names to (input_column, function) tuples
        """
        agg_dict = {}

        # Add base metric aggregations
        for col, funcs in self.base_metrics.items():
            if col in filtered_df.columns:
                for func in funcs:
                    # Special naming for listing_id count
                    if col == 'listing_id' and func == 'count':
                        agg_dict['listings_count'] = (col, func)
                    elif col == 'price_euro' and func == 'mean':
                         agg_dict['price_euro'] = (col, func) # Check naming for topsis
                    elif col == 'price_euro' and func == 'median':
                         agg_dict['median_long_term_listings_price'] = (col, func) # Check naming for topsis
                    elif col == 'number_of_rooms' and func == 'mean':
                         agg_dict['number_of_rooms'] = (col, func) # Check naming
                    elif col == 'surface_m2' and func == 'mean':
                         agg_dict['surface_m2'] = (col, func)
                    else:
                        agg_dict[f'{func}_{col}'] = (col, func)

        # Extract and add user parameters
        user_parameters = self._extract_user_parameters(original_filters, filtered_df)

        if verbose and user_parameters:
            print(f"All user input parameters: {sorted(user_parameters)}")

        # Add aggregations for all user input columns
        for parameter in user_parameters:
            # Skip if it's already in base metrics
            if parameter not in self.base_metrics and parameter != 'district_id':
                # Determine aggregation function based on column name
                if 'dist' in parameter.lower() or 'count' in parameter.lower():
                    # For distance or count columns, use mean
                    mean_key = f'{parameter}' #Removed avg_
                    if mean_key not in agg_dict and parameter in filtered_df.columns:
                        agg_dict[mean_key] = (parameter, 'mean')
                        if verbose:
                            print(f"  Adding mean aggregation for user parameter: {parameter}")
                else:
                    # Default to mean for other columns
                    mean_key = f'avg_{parameter}'
                    if mean_key not in agg_dict and parameter in filtered_df.columns:
                        agg_dict[mean_key] = (parameter, 'mean')
                        if verbose:
                            print(f"  Adding mean aggregation for user parameter: {parameter}")

        return agg_dict

    def _extract_user_parameters(self,
                                 original_filters: List[Dict[str, Any]],
                                 filtered_df: pd.DataFrame) -> Set[str]:
        """
        Extract all parameters from user filters

        Args:
            original_filters: Original filter list
            filtered_df: DataFrame to check column existence

        Returns:
            Set of user parameters that exist in the DataFrame
        """
        user_parameters = set()
        for filter_info in original_filters:
            parameter = filter_info.get('parameter')
            if parameter and parameter in filtered_df.columns:
                user_parameters.add(parameter)
        return user_parameters

    def get_aggregation_preview(self,
                                filtered_df: pd.DataFrame,
                                original_filters: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Preview what would be aggregated without performing the aggregation

        Args:
            filtered_df: DataFrame to analyze
            original_filters: Original filters

        Returns:
            Dictionary with preview information
        """
        if filtered_df.empty:
            return {
                'listings_count': 0,
                'district_count': 0,
                'aggregation_columns': [],
                'user_parameters': []
            }

        agg_dict = self._build_aggregation_dict(filtered_df, original_filters, verbose=False)
        user_params = self._extract_user_parameters(original_filters, filtered_df)

        return {
            'listings_count': len(filtered_df),
            'district_count': filtered_df['district_id'].nunique(),
            'aggregation_columns': list(agg_dict.keys()),
            'user_parameters': sorted(list(user_params)),
            'base_metrics_included': [col for col in self.base_metrics if col in filtered_df.columns]
        }


# Backward compatibility functions
def create_district_aggregation_with_all_user_columns(filtered_df: pd.DataFrame,
                                                      original_listing_filters: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Backward compatibility wrapper for district aggregation
    """
    aggregator = DistrictAggregator()
    result = aggregator.aggregate_listings(filtered_df, original_listing_filters)
    return result.aggregated_df


def extract_and_merge_district_features(district_agg: pd.DataFrame,
                                        district_df: pd.DataFrame,
                                        district_params: List[str]) -> pd.DataFrame:
    """
    Backward compatibility wrapper for district feature merging
    """
    aggregator = DistrictAggregator()
    return aggregator.merge_district_features(district_agg, district_df, district_params)


# # Example usage
# if __name__ == "__main__":
#     import numpy as np

#     # Create sample data
#     sample_listings = pd.read_csv("data_droped_streets.csv")
#     sample_districts = pd.read_csv("district_level_aggregated_data (3).csv")

#     # Filters that were applied
#     filters = [
#         {'parameter': 'price_euro', 'value': 1000, 'operator': '<='},
#         {'parameter': 'number_of_rooms', 'value': 3, 'operator': '>='},
#         {'parameter': 'theft_from_vehicles_cases_count', 'value': None, 'operator': '>='}
#     ]

#     # Create aggregator with default base metrics
#     aggregator = DistrictAggregator()


#     # Get preview
#     preview = aggregator.get_aggregation_preview(sample_listings, filters)
#     print("Aggregation Preview:")
#     print(f"  Will aggregate {preview['listings_count']} listings")
#     print(f"  Into {preview['district_count']} districts")
#     print(f"  User parameters: {preview['user_parameters']}")

#     # Perform full pipeline
#     final_df, result = aggregator.aggregate_and_merge(
#         sample_listings,
#         sample_districts,
#         filters,
#         district_params=['theft_from_vehicles_cases_count','rooms_4_count'],
#         verbose=True
#     )

#     # Display the results
#     print("\n" + result.summary)
#     print(f"\nFinal DataFrame shape: {final_df.shape}")
#     print(f"Columns: {list(final_df.columns)}")

#     # Show the actual dataframe
#     print("\n========== AGGREGATED AND MERGED DATAFRAME ==========")
#     print(final_df.head(10))  # Show first 10 districts


