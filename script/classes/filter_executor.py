import pandas as pd
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class FilterStatus(Enum):
    """Status of filter execution"""
    NO_FILTERS = "no_filters"
    COMPLETED = "completed"
    STOPPED_EARLY = "stopped_early"


@dataclass
class FilterResult:
    """Result of filter execution"""
    filtered_df: pd.DataFrame
    applied_filters: List[str]
    status: FilterStatus
    initial_count: int
    final_count: int

    @property
    def summary(self) -> str:
        """Get a summary of the filter result"""
        return (f"Filter Status: {self.status.value}\n"
                f"Initial listings: {self.initial_count}\n"
                f"Final listings: {self.final_count}\n"
                f"Filters applied: {len(self.applied_filters)}")


class FilterExecutor:
    """
    Executor class for applying filters to listing DataFrame
    with special handling for room count filters
    """

    def __init__(self, min_threshold: int = 20, room_flexibility: float = 0.5):
        """
        Initialize FilterExecutor

        Args:
            min_threshold: Minimum number of listings before stopping
            room_flexibility: Flexibility value for room count filters (default ±0.5)
        """
        self.min_threshold = min_threshold
        self.room_flexibility = room_flexibility
        self._supported_operators = ['<=', '<', '>=', '>', '==']

    def apply_filters(self,
                      df: pd.DataFrame,
                      filters: List[Dict[str, Any]],
                      verbose: bool = True) -> FilterResult:
        """
        Apply listing filters iteratively until threshold is reached

        Args:
            df: DataFrame to filter
            filters: List of filter dictionaries with 'parameter', 'value', 'operator', 'priority'
            verbose: Whether to print progress

        Returns:
            FilterResult object containing filtered DataFrame and metadata
        """

        initial_count = len(df)
        if not filters:
            if verbose:
                print("No listing filters to apply")
            return FilterResult(
                filtered_df=df,
                applied_filters=[],
                status=FilterStatus.NO_FILTERS,
                initial_count=initial_count,
                final_count=initial_count
            )

        if verbose:
            print(f"Starting iterative filtering with {initial_count} listings")
        
        filters = sorted(filters, key=lambda f: f['priority'])
        print("============================")
        print(filters)
        print("============================")
        filtered_df = df.copy()
        applied_filters = []

        for i, filter_info in enumerate(filters):
            parameter = filter_info['parameter']
            value = filter_info['value']
            operator = filter_info.get('operator', '<=') #If no operator apply <= by default
            priority = filter_info.get('priority', 99)  #If no priority apply lowest by default

            # Validate operator
            if operator not in self._supported_operators:
                raise ValueError(f"Unsupported operator: {operator}")

            count_before = len(filtered_df)

            # Apply the filter
            filtered_df = self._apply_single_filter(filtered_df, filter_info)
            count_after = len(filtered_df)

            # Track what was applied
            filter_desc = f"{parameter} {operator} {value} (priority {priority})"
            applied_filters.append(filter_desc)

            if verbose:
                print(f"Applied filter {i + 1}/{len(filters)}: {filter_desc}")
                print(f"  Result: {count_before} → {count_after} listings")

            # Check threshold
            if count_after < self.min_threshold:
                if verbose:
                    print(f"Hit threshold: {count_after} < {self.min_threshold} listings - stopping early")
                return FilterResult(
                    filtered_df=filtered_df,
                    applied_filters=applied_filters,
                    status=FilterStatus.STOPPED_EARLY,
                    initial_count=initial_count,
                    final_count=count_after
                )

        if verbose:
            print(f"All filters applied successfully: {len(filtered_df)} listings remaining")

        return FilterResult(
            filtered_df=filtered_df,
            applied_filters=applied_filters,
            status=FilterStatus.COMPLETED,
            initial_count=initial_count,
            final_count=len(filtered_df)
        )

    def _apply_single_filter(self,
                             df: pd.DataFrame,
                             filter_info: Dict[str, Any]) -> pd.DataFrame:
        """
        Apply single filter with special handling for number_of_rooms

        Args:
            df: DataFrame to filter
            filter_info: Dictionary with filter parameters

        Returns:
            Filtered DataFrame
        """
        parameter = filter_info['parameter']
        value = filter_info['value']
        operator = filter_info.get('operator', '<=')

        # Special handling for rooms - use flexibility by default
        if parameter == 'number_of_rooms':
            return self._apply_room_filter(df, parameter, value, operator)

        # Standard operators for other parameters
        return self._apply_standard_filter(df, parameter, value, operator)

    def _apply_room_filter(self,
                           df: pd.DataFrame,
                           parameter: str,
                           value: float,
                           operator: str) -> pd.DataFrame:
        """
        Apply room filter with flexibility logic (±0.5 by default)

        Args:
            df: DataFrame to filter
            parameter: Column name for rooms
            value: Target room count
            operator: Comparison operator

        Returns:
            Filtered DataFrame
        """
        flex = self.room_flexibility

        if operator == '>=':
            # Allow flexibility downward: >=2 means >=1.5
            return df[df[parameter] >= (value - flex)]
        elif operator == '>':
            # Strict greater than with flexibility: >2 means >=1.5
            return df[df[parameter] >= (value - flex)]
        elif operator == '<=':
            # Allow flexibility upward: <=3 means <=3.5
            return df[df[parameter] <= (value + flex)]
        elif operator == '<':
            # Strict less than with flexibility: <3 means <=3.5
            return df[df[parameter] <= (value + flex)]
        else:  # '==' case
            # For exact match, use ±flexibility range
            return df[(df[parameter] >= (value - flex)) &
                      (df[parameter] <= (value + flex))]

    def _apply_standard_filter(self,
                               df: pd.DataFrame,
                               parameter: str,
                               value: Any,
                               operator: str) -> pd.DataFrame:
        """
        Apply standard filter without special logic

        Args:
            df: DataFrame to filter
            parameter: Column name to filter
            value: Value to compare against
            operator: Comparison operator

        Returns:
            Filtered DataFrame
        """
        if operator == '<=':
            return df[df[parameter] <= value]
        elif operator == '<':
            return df[df[parameter] < value]
        elif operator == '>=':
            return df[df[parameter] >= value]
        elif operator == '>':
            return df[df[parameter] > value]
        elif operator == '==':
            return df[df[parameter] == value]
        else:
            raise ValueError(f"Unsupported operator: {operator}")

    def get_filter_statistics(self,
                              df: pd.DataFrame,
                              filters: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Get statistics about how filters would affect the DataFrame

        Args:
            df: DataFrame to analyze
            filters: List of filters to analyze

        Returns:
            Dictionary with filter statistics
        """
        stats = {
            'initial_count': len(df),
            'filter_impacts': []
        }

        current_df = df.copy()

        for filter_info in filters:
            count_before = len(current_df)
            current_df = self._apply_single_filter(current_df, filter_info)
            count_after = len(current_df)

            stats['filter_impacts'].append({
                'filter': f"{filter_info['parameter']} {filter_info.get('operator', '<=')} {filter_info['value']}",
                'listings_removed': count_before - count_after,
                'listings_remaining': count_after,
                'removal_percentage': ((count_before - count_after) / count_before * 100) if count_before > 0 else 0
            })

        stats['final_count'] = len(current_df)
        stats['total_removed'] = stats['initial_count'] - stats['final_count']
        stats['total_removal_percentage'] = (
            (stats['total_removed'] / stats['initial_count'] * 100)
            if stats['initial_count'] > 0 else 0
        )

        return stats

    def validate_filters(self, filters: List[Dict[str, Any]]) -> List[str]:
        """
        Validate filter configurations

        Args:
            filters: List of filter dictionaries to validate

        Returns:
            List of validation errors (empty if valid)
        """
        errors = []

        for i, filter_info in enumerate(filters):
            # Check required fields
            if 'parameter' not in filter_info:
                errors.append(f"Filter {i + 1}: Missing 'parameter' field")
            if 'value' not in filter_info:
                errors.append(f"Filter {i + 1}: Missing 'value' field")

            # Check operator validity
            operator = filter_info.get('operator', '<=')
            if operator not in self._supported_operators:
                errors.append(f"Filter {i + 1}: Unsupported operator '{operator}'")

        return errors


# Example usage and compatibility functions
def apply_single_listing_filter_with_rooms_logic(df: pd.DataFrame,
                                                 filter_info: Dict[str, Any]) -> pd.DataFrame:
    """
    Backward compatibility wrapper for single filter application
    """
    executor = FilterExecutor()
    return executor._apply_single_filter(df, filter_info)


def apply_listing_filters_iteratively(listings_df: pd.DataFrame,
                                      listing_filters: List[Dict[str, Any]],
                                      min_threshold: int = 20) -> Tuple[pd.DataFrame, List[str], str]:
    """
    Backward compatibility wrapper for iterative filter application
    """
    executor = FilterExecutor(min_threshold=min_threshold)
    result = executor.apply_filters(listings_df, listing_filters)
    return result.filtered_df, result.applied_filters, result.status.value


# # Example usage
# if __name__ == "__main__":
#     # Create sample data
#     import numpy as np

#     sample_df = pd.read_csv("data_droped_streets.csv")

#     # Define filters
#     filters = [
#         {'parameter': 'number_of_rooms', 'value': 3, 'operator': '>=', 'priority': 1},
#         {'parameter': 'price_euro', 'value': 1000, 'operator': '<=', 'priority': 1},
#         {'parameter': 'surface_m2', 'value': 50, 'operator': '>=', 'priority': 5}
#     ]

#     # Create executor and apply filters
#     executor = FilterExecutor(min_threshold=20)

#     # Validate filters first
#     errors = executor.validate_filters(filters)
#     if errors:
#         print("Validation errors:", errors)
#     else:
#         # Apply filters
#         result = executor.apply_filters(sample_df, filters, verbose=True)

#         # Print summary
#         print("\n" + result.summary)

#         # Get statistics
#         stats = executor.get_filter_statistics(sample_df, filters)
#         print(f"\nFilter Statistics:")
#         print(f"  Total removed: {stats['total_removed']} ({stats['total_removal_percentage']:.1f}%)")