# """
# Custom TOPSIS Class for Pre-Aggregated District Data
# ==================================================

# This class works with user-specified columns only and handles listings_count specially.
# """

# import pandas as pd
# import numpy as np
# from typing import List, Dict, Tuple, Optional
# import warnings


# class TOPSIS_ranking_algorithm:
#     """
#     TOPSIS implementation for pre-aggregated district-level data.
#     Uses only user-specified columns with priority-based weighting.
#     """

#     def __init__(self, df: pd.DataFrame, district_col: str = 'district_id'):
#         """
#         Initialize the TOPSIS class.

#         Args:
#             df (pd.DataFrame): Pre-aggregated district-level dataframe
#             district_col (str): Column name containing district identifiers
#         """
#         self._validate_input_data(df, district_col)
#         self.df = df.copy()
#         self.district_col = district_col
        
#         # Comprehensive column categories for cost/benefit assignment
#         self.column_categories = {
#             'district': ['district_id', 'district'],
#             'price_cost': ['price', 'cost', 'rent', 'value'],
#             'count_benefit': ['count', 'number_of_rooms', 'surface_m2', 'listings_count', 'rooms_', 'teachers_count', 'students_count', 'beds_count'],
#             'distance_cost': ['dist', 'distance', '_km'],
#             'density_benefit': ['density', 'ratio', 'per_', '_per_'],
#             'crime_cost': ['crime', 'theft', 'vandalism', 'graffiti', 'assault', 'robbery', 'burglary', 'arson', 'coercion', 'drug_crimes'],
#             'area_benefit': ['area', 'space', '_ha', '_sqm'],
#             'population_neutral': ['population', 'gender', 'nationality', 'marital', 'religion', 'age_'],
#             'safety_cost': ['violent_crime', 'serious_assault', 'street_robbery'],
#             'infrastructure_benefit': ['hospitals', 'schools', 'kindergartens', 'transport', 'ubahn', 'bus_tram', 'universities', 'banks', 'atms'],
#             'amenities_benefit': ['venues', 'restaurants', 'bars', 'cafes', 'pools', 'parks', 'playgrounds'],
#             'accessibility_benefit': ['wheelchair'],
#             'education_benefit': ['students_per_teacher', 'teachers', 'schools'],
#             'percentage_neutral': ['_pct', '_ratio']
#         }
        
#         self.valid_operators = ['<=', '>=', '==', '<', '>']

#     def _validate_input_data(self, df: pd.DataFrame, district_col: str) -> None:
#         """Validate input data and parameters."""
#         if not isinstance(df, pd.DataFrame):
#             raise TypeError("Input 'df' must be a pandas DataFrame")
#         if df.empty:
#             raise ValueError("Input dataframe cannot be empty")
#         if district_col not in df.columns:
#             raise ValueError(f"District column '{district_col}' not found in dataframe columns")
#         if df[district_col].isna().all():
#             raise ValueError(f"District column '{district_col}' contains only NaN values")

#     def _determine_cost_benefit_type(self, parameter: str, operator: str = None) -> str:
#         """
#         Determine if a parameter should be treated as cost or benefit criterion.
#         Enhanced logic with comprehensive real estate domain knowledge.
#         """
#         # Operator-based override (highest priority)
#         if operator is not None:
#             if operator in ['<=', '<']:
#                 return 'cost'  # Lower values are better
#             elif operator in ['>=', '>', '==']:
#                 return 'benefit'  # Higher values are better

#         # Fallback to column type defaults
#         parameter_lower = parameter.lower()

#         # Check each category
#         for category, keywords in self.column_categories.items():
#             if any(keyword.lower() in parameter_lower for keyword in keywords):
#                 if 'cost' in category:
#                     return 'cost'
#                 elif 'benefit' in category:
#                     return 'benefit'
#                 elif 'neutral' in category:
#                     # For neutral categories, use some heuristics
#                     if 'pct' in parameter_lower or 'ratio' in parameter_lower:
#                         return 'benefit'
#                     else:
#                         return 'benefit'
#                 elif 'district' in category:
#                     continue

#         # Safe default for unknown parameters
#         return 'benefit'

#     def _validate_user_input(self, user_input: List[Dict]) -> List[Dict]:
#         """
#         Validate and normalize user input format and content.
#         """
#         if not isinstance(user_input, list) or len(user_input) == 0:
#             raise ValueError("user_input must be a non-empty list")

#         normalized_input = []

#         for i, item in enumerate(user_input):
#             if not isinstance(item, dict):
#                 raise ValueError(f"Item {i} in user_input must be a dictionary")

#             if 'parameter' not in item:
#                 raise ValueError(f"Item {i} must contain 'parameter' key")

#             # Skip parameters that don't exist in dataframe
#             if item['parameter'] not in self.df.columns:
#                 print(f"Warning: Parameter '{item['parameter']}' not found in dataframe - ignoring")
#                 continue

#             # Create normalized item
#             normalized_item = {'parameter': item['parameter']}

#             # Handle missing operator - default to '<='
#             if 'operator' not in item or item['operator'] is None:
#                 normalized_item['operator'] = '<='
#             else:
#                 if item['operator'] not in self.valid_operators:
#                     raise ValueError(f"Invalid operator '{item['operator']}' in item {i}")
#                 normalized_item['operator'] = item['operator']

#             # Handle missing value - use median of column 
#             if 'value' not in item or item['value'] is None or item['value'] == '':
#                 numeric_data = pd.to_numeric(self.df[item['parameter']], errors='coerce')
#                 median_value = numeric_data.median()
#                 if pd.isna(median_value):
#                     raise ValueError(f"Cannot calculate median for parameter '{item['parameter']}'")
#                 normalized_item['value'] = median_value
#             # Handle range dictionaries from relaxation !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!Should be handled in relaxation
#             elif isinstance(item['value'], dict) and 'min' in item['value'] and 'max' in item['value']:
#                 normalized_item['value'] = (item['value']['min'] + item['value']['max']) / 2
#                 if item['operator'] == '==':
#                     normalized_item['operator'] = '<='
#             elif not isinstance(item['value'], (int, float)):
#                 raise ValueError(f"Value in item {i} must be numeric, got: {type(item['value'])} = {item['value']}")
#             else:
#                 normalized_item['value'] = item['value']

#             # Handle missing priority - auto-assign based on order
#             if 'priority' not in item or item['priority'] is None:
#                 normalized_item['priority'] = i + 1
#             else:
#                 if not isinstance(item['priority'], int) or item['priority'] <= 0:
#                     raise ValueError(f"Priority in item {i} must be a positive integer")
#                 normalized_item['priority'] = item['priority']

#             normalized_input.append(normalized_item)

#         if len(normalized_input) == 0:
#             raise ValueError("No valid parameters found in dataframe")

#         return normalized_input

#     def _calculate_priority_weights(self, priorities: List[int]) -> np.ndarray:
#         """Calculate normalized weights from priority levels."""
#         max_priority = max(priorities)
#         weights = np.array([max_priority - p + 1 for p in priorities], dtype=float)
#         return weights / np.sum(weights)

#     def _prepare_decision_matrix(self, user_input: List[Dict]) -> Tuple[pd.DataFrame, List[str], np.ndarray, List[str]]:
#         """
#         Prepare decision matrix using ONLY user-specified columns.
#         """
#         # Get only user-specified parameters that exist in dataframe
#         valid_input = [item for item in user_input if item['parameter'] in self.df.columns]
        
#         if len(valid_input) == 0:
#             raise ValueError("No valid user parameters found in dataframe")
        
#         parameters = [item['parameter'] for item in valid_input]
#         priorities = [item['priority'] for item in valid_input]
        
#         print(f"Using {len(parameters)} user-specified columns for TOPSIS analysis")
#         print(f"Parameters: {parameters}")
        
#         # Use pre-aggregated data as-is, set district_id as index
#         aggregated_data = self.df.set_index(self.district_col)[parameters].copy()
        
#         # Handle missing values
#         if aggregated_data.isna().any().any():
#             warnings.warn("Missing values detected in data. Using forward fill.")
#             aggregated_data = aggregated_data.fillna(method='ffill').fillna(method='bfill')
        
#         # Calculate weights from priorities
#         weights = self._calculate_priority_weights(priorities)
        
#         # Determine cost/benefit types for parameters
#         cost_benefit_types = []
#         for item in valid_input:
#             cb_type = self._determine_cost_benefit_type(item['parameter'], item['operator'])
#             cost_benefit_types.append(cb_type)
        
#         return aggregated_data, parameters, weights, cost_benefit_types

#     def _normalize_matrix(self, matrix: np.ndarray, method: str = 'vector') -> np.ndarray:
#         """Normalize the decision matrix using specified method."""
#         if method == 'vector':
#             normalized = np.zeros_like(matrix, dtype=float)
#             for j in range(matrix.shape[1]):
#                 col_norm = np.sqrt(np.sum(matrix[:, j] ** 2))
#                 if col_norm > 0:
#                     normalized[:, j] = matrix[:, j] / col_norm
#                 else:
#                     normalized[:, j] = matrix[:, j]
#             return normalized
#         elif method == 'minmax':
#             normalized = np.zeros_like(matrix, dtype=float)
#             for j in range(matrix.shape[1]):
#                 col_min = np.min(matrix[:, j])
#                 col_max = np.max(matrix[:, j])
#                 if col_max - col_min > 0:
#                     normalized[:, j] = (matrix[:, j] - col_min) / (col_max - col_min)
#                 else:
#                     normalized[:, j] = np.ones(matrix.shape[0])
#             return normalized
#         else:
#             raise ValueError(f"Unknown normalization method: {method}")

#     def _calculate_ideal_solutions(self, weighted_matrix: np.ndarray,
#                                  cost_benefit_types: List[str]) -> Tuple[np.ndarray, np.ndarray]:
#         """Calculate positive and negative ideal solutions."""
#         positive_ideal = np.zeros(weighted_matrix.shape[1])
#         negative_ideal = np.zeros(weighted_matrix.shape[1])

#         for j, cb_type in enumerate(cost_benefit_types):
#             if cb_type == 'benefit':
#                 positive_ideal[j] = np.max(weighted_matrix[:, j])
#                 negative_ideal[j] = np.min(weighted_matrix[:, j])
#             else:  # cost
#                 positive_ideal[j] = np.min(weighted_matrix[:, j])
#                 negative_ideal[j] = np.max(weighted_matrix[:, j])

#         return positive_ideal, negative_ideal

#     def _calculate_distances(self, weighted_matrix: np.ndarray,
#                            positive_ideal: np.ndarray,
#                            negative_ideal: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
#         """Calculate Euclidean distances to ideal solutions."""
#         dist_positive = np.sqrt(np.sum((weighted_matrix - positive_ideal) ** 2, axis=1))
#         dist_negative = np.sqrt(np.sum((weighted_matrix - negative_ideal) ** 2, axis=1))
#         return dist_positive, dist_negative

#     def _calculate_closeness_coefficient(self, dist_positive: np.ndarray,
#                                        dist_negative: np.ndarray) -> np.ndarray:
#         """Calculate relative closeness coefficient."""
#         denominator = dist_positive + dist_negative
#         closeness = np.where(denominator > 0,
#                            dist_negative / denominator,
#                            0.5)
#         return closeness

#     def rank_districts(self, user_input: List[Dict],
#                       normalization_method: str = 'vector',
#                       include_details: bool = False,
#                       include_listings_count: bool = True) -> pd.DataFrame:
#         """
#         Main method to rank districts using TOPSIS algorithm.
        
#         Args:
#             user_input (List[Dict]): User preferences with operators
#             normalization_method (str): Normalization method ('vector' or 'minmax')
#             include_details (bool): Whether to include detailed intermediate results
#             include_listings_count (bool): Whether to include listings_count in results
            
#         Returns:
#             pd.DataFrame: Ranked districts with scores
#         """
#         try:
#             # Validate user input
#             normalized_user_input = self._validate_user_input(user_input)

#             # Prepare decision matrix with user-specified columns only
#             aggregated_data, parameters, weights, cost_benefit_types = self._prepare_decision_matrix(normalized_user_input)

#             # Handle single district case
#             if len(aggregated_data) == 1:
#                 result = pd.DataFrame({
#                     self.district_col: aggregated_data.index,
#                     'topsis_score': [100.0],
#                     'rank': [1]
#                 })
                
#                 # Add listings_count if requested and available
#                 if include_listings_count and 'listings_count' in self.df.columns:
#                     result['listings_count'] = self.df.set_index(self.district_col).loc[result[self.district_col].iloc[0], 'listings_count']
                
#                 return result

#             # Extract decision matrix
#             decision_matrix = aggregated_data.values

#             # TOPSIS algorithm steps
#             normalized_matrix = self._normalize_matrix(decision_matrix, normalization_method)
#             weighted_matrix = normalized_matrix * weights
#             positive_ideal, negative_ideal = self._calculate_ideal_solutions(weighted_matrix, cost_benefit_types)
#             dist_positive, dist_negative = self._calculate_distances(weighted_matrix, positive_ideal, negative_ideal)
#             closeness_scores = self._calculate_closeness_coefficient(dist_positive, dist_negative)

#             # Create results dataframe
#             results = pd.DataFrame({
#                 self.district_col: aggregated_data.index,
#                 'topsis_score': np.round(closeness_scores * 100, 2)
#             })

#             # Sort by score and add rank
#             results = results.sort_values('topsis_score', ascending=False).reset_index(drop=True)
#             results['rank'] = range(1, len(results) + 1)

#             # Add listings_count if requested and available
#             if include_listings_count and 'listings_count' in self.df.columns:
#                 district_to_listings = self.df.set_index(self.district_col)['listings_count'].to_dict()
#                 results['listings_count'] = results[self.district_col].map(district_to_listings)

#             # Add details if requested
#             if include_details:
#                 # Add parameter values for user-specified columns
#                 for param in parameters:
#                     values = results[self.district_col].map(aggregated_data[param])
#                     if pd.api.types.is_numeric_dtype(values.dtype):
#                         results[param] = np.round(values, 2)
#                     else:
#                         results[param] = values

#                 # Store analysis details
#                 self.last_analysis_details = {
#                     'parameters_used': parameters,
#                     'cost_benefit_classification': pd.DataFrame({
#                         'parameter': parameters,
#                         'cost_benefit_type': cost_benefit_types,
#                         'weight': weights,
#                         'operator': [item['operator'] for item in normalized_user_input]
#                     }),
#                     'positive_ideal': positive_ideal,
#                     'negative_ideal': negative_ideal
#                 }

#             return results

#         except Exception as e:
#             raise RuntimeError(f"TOPSIS calculation failed: {str(e)}") from e

#     def explain_analysis(self) -> Dict:
#         """Explain the analysis setup and column classifications."""
#         if not hasattr(self, 'last_analysis_details'):
#             return {"error": "No analysis has been run yet. Call rank_districts() first."}
        
#         return self.last_analysis_details


"""
Custom TOPSIS Class for Pre-Aggregated District Data
==================================================

This class works with user-specified columns only and handles listings_count specially.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Optional
import warnings


class TOPSIS_ranking_algorithm:
    """
    TOPSIS implementation for pre-aggregated district-level data.
    Uses only user-specified columns with priority-based weighting.
    """

    def __init__(self, df: pd.DataFrame, district_col: str = 'district_id'):
        """
        Initialize the TOPSIS class.

        Args:
            df (pd.DataFrame): Pre-aggregated district-level dataframe
            district_col (str): Column name containing district identifiers
        """
        self._validate_input_data(df, district_col)
        self.df = df.copy()
        self.district_col = district_col
        
        # Comprehensive column categories for cost/benefit assignment
        self.column_categories = {
            'district': ['district_id', 'district'],
            'price_cost': ['price', 'cost', 'rent', 'value'],
            'count_benefit': ['count', 'number_of_rooms', 'surface_m2', 'listings_count', 'rooms_', 'teachers_count', 'students_count', 'beds_count'],
            'distance_cost': ['dist', 'distance', '_km'],
            'density_benefit': ['density', 'ratio', 'per_', '_per_'],
            'crime_cost': ['crime', 'theft', 'vandalism', 'graffiti', 'assault', 'robbery', 'burglary', 'arson', 'coercion', 'drug_crimes'],
            'area_benefit': ['area', 'space', '_ha', '_sqm'],
            'population_neutral': ['population', 'gender', 'nationality', 'marital', 'religion', 'age_'],
            'safety_cost': ['violent_crime', 'serious_assault', 'street_robbery'],
            'infrastructure_benefit': ['hospitals', 'schools', 'kindergartens', 'transport', 'ubahn', 'bus_tram', 'universities', 'banks', 'atms'],
            'amenities_benefit': ['venues', 'restaurants', 'bars', 'cafes', 'pools', 'parks', 'playgrounds'],
            'accessibility_benefit': ['wheelchair'],
            'education_benefit': ['students_per_teacher', 'teachers', 'schools'],
            'percentage_neutral': ['_pct', '_ratio']
        }
        
        self.valid_operators = ['<=', '>=', '==', '<', '>']

    def _validate_input_data(self, df: pd.DataFrame, district_col: str) -> None:
        """Validate input data and parameters."""
        if not isinstance(df, pd.DataFrame):
            raise TypeError("Input 'df' must be a pandas DataFrame")
        if df.empty:
            raise ValueError("Input dataframe cannot be empty")
        if district_col not in df.columns:
            raise ValueError(f"District column '{district_col}' not found in dataframe columns")
        if df[district_col].isna().all():
            raise ValueError(f"District column '{district_col}' contains only NaN values")

    def _determine_cost_benefit_type(self, parameter: str, operator: str = None) -> str:
        """
        Determine if a parameter should be treated as cost or benefit criterion.
        Enhanced logic with comprehensive real estate domain knowledge.
        """
        # Operator-based override (highest priority)
        if operator is not None:
            if operator in ['<=', '<']:
                return 'cost'  # Lower values are better
            elif operator in ['>=', '>', '==']:
                return 'benefit'  # Higher values are better

        # Fallback to column type defaults
        parameter_lower = parameter.lower()

        # Check each category
        for category, keywords in self.column_categories.items():
            if any(keyword.lower() in parameter_lower for keyword in keywords):
                if 'cost' in category:
                    return 'cost'
                elif 'benefit' in category:
                    return 'benefit'
                elif 'neutral' in category:
                    # For neutral categories, use some heuristics
                    if 'pct' in parameter_lower or 'ratio' in parameter_lower:
                        return 'benefit'
                    else:
                        return 'benefit'
                elif 'district' in category:
                    continue

        # Safe default for unknown parameters
        return 'benefit'

    def _validate_user_input(self, user_input: List[Dict]) -> List[Dict]:
        """
        Validate and normalize user input format and content.
        """
        if not isinstance(user_input, list) or len(user_input) == 0:
            raise ValueError("user_input must be a non-empty list")

        normalized_input = []

        for i, item in enumerate(user_input):
            if not isinstance(item, dict):
                raise ValueError(f"Item {i} in user_input must be a dictionary")

            if 'parameter' not in item:
                raise ValueError(f"Item {i} must contain 'parameter' key")

            # Skip parameters that don't exist in dataframe
            if item['parameter'] not in self.df.columns:
                print(f"Warning: Parameter '{item['parameter']}' not found in dataframe - ignoring")
                continue

            # Create normalized item
            normalized_item = {'parameter': item['parameter']}

            # Handle missing operator - default to '<='
            if 'operator' not in item or item['operator'] is None:
                normalized_item['operator'] = '<='
            else:
                if item['operator'] not in self.valid_operators:
                    raise ValueError(f"Invalid operator '{item['operator']}' in item {i}")
                normalized_item['operator'] = item['operator']

            # Handle missing value - use median of column
            if 'value' not in item or item['value'] is None or item['value'] == '':
                numeric_data = pd.to_numeric(self.df[item['parameter']], errors='coerce')
                median_value = numeric_data.median()
                if pd.isna(median_value):
                    raise ValueError(f"Cannot calculate median for parameter '{item['parameter']}'")
                normalized_item['value'] = median_value
            # Handle range dictionaries from relaxation
            elif isinstance(item['value'], dict) and 'min' in item['value'] and 'max' in item['value']:
                normalized_item['value'] = (item['value']['min'] + item['value']['max']) / 2
                if item['operator'] == '==':
                    normalized_item['operator'] = '<='
            elif not isinstance(item['value'], (int, float)):
                raise ValueError(f"Value in item {i} must be numeric, got: {type(item['value'])} = {item['value']}")
            else:
                normalized_item['value'] = item['value']

            # Handle missing priority - auto-assign based on order
            if 'priority' not in item or item['priority'] is None:
                normalized_item['priority'] = i + 1
            else:
                if not isinstance(item['priority'], int) or item['priority'] <= 0:
                    raise ValueError(f"Priority in item {i} must be a positive integer")
                normalized_item['priority'] = item['priority']

            normalized_input.append(normalized_item)

        if len(normalized_input) == 0:
            raise ValueError("No valid parameters found in dataframe")

        return normalized_input

    def _calculate_priority_weights(self, priorities: List[int]) -> np.ndarray:
        """Calculate normalized weights from priority levels."""
        max_priority = max(priorities)
        weights = np.array([max_priority - p + 1 for p in priorities], dtype=float)
        return weights / np.sum(weights)

    def _prepare_decision_matrix(self, user_input: List[Dict]) -> Tuple[pd.DataFrame, List[str], np.ndarray, List[str]]:
        """
        Prepare decision matrix using ONLY user-specified columns.
        """
        

        # Get only user-specified parameters that exist in dataframe
        valid_input = [item for item in user_input if item['parameter'] in self.df.columns]
        
        if len(valid_input) == 0:
            raise ValueError("No valid user parameters found in dataframe")
        
        parameters = [item['parameter'] for item in valid_input]
        priorities = [item['priority'] for item in valid_input]
        
        print(f"Using {len(parameters)} user-specified columns for TOPSIS analysis")
        print(f"Parameters: {parameters}")
        
        # Use pre-aggregated data as-is, set district_id as index
        aggregated_data = self.df.set_index(self.district_col)[parameters].copy()
        
        # Handle missing values
        if aggregated_data.isna().any().any():
            warnings.warn("Missing values detected in data. Using forward fill.")
            aggregated_data = aggregated_data.fillna(method='ffill').fillna(method='bfill')
        
        # Calculate weights from priorities
        weights = self._calculate_priority_weights(priorities)
        
        # Determine cost/benefit types for parameters
        cost_benefit_types = []
        for item in valid_input:
            cb_type = self._determine_cost_benefit_type(item['parameter'], item['operator'])
            cost_benefit_types.append(cb_type)
        
        return aggregated_data, parameters, weights, cost_benefit_types

    def _normalize_matrix(self, matrix: np.ndarray, method: str = 'vector') -> np.ndarray:
        """Normalize the decision matrix using specified method."""
        if method == 'vector':
            normalized = np.zeros_like(matrix, dtype=float)
            for j in range(matrix.shape[1]):
                col_norm = np.sqrt(np.sum(matrix[:, j] ** 2))
                if col_norm > 0:
                    normalized[:, j] = matrix[:, j] / col_norm
                else:
                    normalized[:, j] = matrix[:, j]
            return normalized
        elif method == 'minmax':
            normalized = np.zeros_like(matrix, dtype=float)
            for j in range(matrix.shape[1]):
                col_min = np.min(matrix[:, j])
                col_max = np.max(matrix[:, j])
                if col_max - col_min > 0:
                    normalized[:, j] = (matrix[:, j] - col_min) / (col_max - col_min)
                else:
                    normalized[:, j] = np.ones(matrix.shape[0])
            return normalized
        else:
            raise ValueError(f"Unknown normalization method: {method}")

    def _calculate_ideal_solutions(self, weighted_matrix: np.ndarray,
                                 cost_benefit_types: List[str]) -> Tuple[np.ndarray, np.ndarray]:
        """Calculate positive and negative ideal solutions."""
        positive_ideal = np.zeros(weighted_matrix.shape[1])
        negative_ideal = np.zeros(weighted_matrix.shape[1])

        for j, cb_type in enumerate(cost_benefit_types):
            if cb_type == 'benefit':
                positive_ideal[j] = np.max(weighted_matrix[:, j])
                negative_ideal[j] = np.min(weighted_matrix[:, j])
            else:  # cost
                positive_ideal[j] = np.min(weighted_matrix[:, j])
                negative_ideal[j] = np.max(weighted_matrix[:, j])

        return positive_ideal, negative_ideal

    def _calculate_distances(self, weighted_matrix: np.ndarray,
                           positive_ideal: np.ndarray,
                           negative_ideal: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Calculate Euclidean distances to ideal solutions."""
        dist_positive = np.sqrt(np.sum((weighted_matrix - positive_ideal) ** 2, axis=1))
        dist_negative = np.sqrt(np.sum((weighted_matrix - negative_ideal) ** 2, axis=1))
        return dist_positive, dist_negative

    def _apply_confidence_weighting(self, results: pd.DataFrame) -> pd.DataFrame:
        """
        Apply confidence weighting based on listings count.

        Uses sqrt-based confidence weighting to adjust TOPSIS scores based on
        the number of apartments per district. Districts with more apartments
        get higher confidence weights.

        Args:
            results (pd.DataFrame): TOPSIS results dataframe with listings_count

        Returns:
            pd.DataFrame: Results with confidence weighting applied
        """
        if 'listings_count' not in results.columns:
            warnings.warn("listings_count not found in results - skipping confidence weighting")
            return results

        # Calculate sqrt-based confidence weights
        max_sqrt = np.max(np.sqrt(results['listings_count']))
        if max_sqrt == 0:
            warnings.warn("All listings_count values are 0 - skipping confidence weighting")
            return results
            
        confidence_weights = np.sqrt(results['listings_count']) / max_sqrt

        # Apply confidence weighting to TOPSIS scores
        original_scores = results['topsis_score'].copy()
        results['topsis_score'] = (original_scores * confidence_weights).round(2)

        # Re-rank based on confidence-adjusted scores
        results = results.sort_values('topsis_score', ascending=False).reset_index(drop=True)
        results['rank'] = range(1, len(results) + 1)

        return results

    def _calculate_closeness_coefficient(self, dist_positive: np.ndarray,
                                       dist_negative: np.ndarray) -> np.ndarray:
        """Calculate relative closeness coefficient."""
        denominator = dist_positive + dist_negative
        closeness = np.where(denominator > 0,
                           dist_negative / denominator,
                           0.5)
        return closeness

    def rank_districts(self, user_input: List[Dict],
                      normalization_method: str = 'vector',
                      include_details: bool = False,
                      include_listings_count: bool = True,
                      apply_confidence_weighting: bool = True) -> pd.DataFrame:
        """
        Main method to rank districts using TOPSIS algorithm.
        
        Args:
            user_input (List[Dict]): User preferences with operators
            normalization_method (str): Normalization method ('vector' or 'minmax')
            include_details (bool): Whether to include detailed intermediate results
            include_listings_count (bool): Whether to include listings_count in results
            
        Returns:
            pd.DataFrame: Ranked districts with scores
        """
        try:
            # Validate user input
            normalized_user_input = self._validate_user_input(user_input)

            # Prepare decision matrix with user-specified columns only
            aggregated_data, parameters, weights, cost_benefit_types = self._prepare_decision_matrix(normalized_user_input)

            # Handle single district case
            if len(aggregated_data) == 1:
                result = pd.DataFrame({
                    self.district_col: aggregated_data.index,
                    'topsis_score': [100.0],
                    'rank': [1]
                })
                
                # Add listings_count if requested and available
                if include_listings_count and 'listings_count' in self.df.columns:
                    result['listings_count'] = self.df.set_index(self.district_col).loc[result[self.district_col].iloc[0], 'listings_count']
                
                return result

            # Extract decision matrix
            decision_matrix = aggregated_data.values

            # TOPSIS algorithm steps
            normalized_matrix = self._normalize_matrix(decision_matrix, normalization_method)
            weighted_matrix = normalized_matrix * weights
            positive_ideal, negative_ideal = self._calculate_ideal_solutions(weighted_matrix, cost_benefit_types)
            dist_positive, dist_negative = self._calculate_distances(weighted_matrix, positive_ideal, negative_ideal)
            closeness_scores = self._calculate_closeness_coefficient(dist_positive, dist_negative)

            # Create results dataframe
            results = pd.DataFrame({
                self.district_col: aggregated_data.index,
                'topsis_score': np.round(closeness_scores * 100, 2)
            })

            # Sort by score and add rank
            results = results.sort_values('topsis_score', ascending=False).reset_index(drop=True)
            results['rank'] = range(1, len(results) + 1)

            # Add listings_count if requested and available
            if include_listings_count and 'listings_count' in self.df.columns:
                district_to_listings = self.df.set_index(self.district_col)['listings_count'].to_dict()
                results['listings_count'] = results[self.district_col].map(district_to_listings)

            # Apply confidence weighting if requested and listings_count is available
            if apply_confidence_weighting and 'listings_count' in results.columns:
                results = self._apply_confidence_weighting(results)

            # Add details if requested
            if include_details:
                # Add parameter values for user-specified columns
                for param in parameters:
                    values = results[self.district_col].map(aggregated_data[param])
                    if pd.api.types.is_numeric_dtype(values.dtype):
                        results[param] = np.round(values, 2)
                    else:
                        results[param] = values

                # Store analysis details
                self.last_analysis_details = {
                    'parameters_used': parameters,
                    'cost_benefit_classification': pd.DataFrame({
                        'parameter': parameters,
                        'cost_benefit_type': cost_benefit_types,
                        'weight': weights,
                        'operator': [item['operator'] for item in normalized_user_input]
                    }),
                    'positive_ideal': positive_ideal,
                    'negative_ideal': negative_ideal
                }

            return results

        except Exception as e:
            raise RuntimeError(f"TOPSIS calculation failed: {str(e)}") from e

    def explain_analysis(self) -> Dict:
        """Explain the analysis setup and column classifications."""
        if not hasattr(self, 'last_analysis_details'):
            return {"error": "No analysis has been run yet. Call rank_districts() first."}
        
        return self.last_analysis_details