

"""
Fixed TOPSIS Class for Pre-Aggregated District Data
================================================

This version is specifically designed to work with pre-aggregated district-level data
without additional aggregation or column filtering.
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Optional, Union
import warnings


class TOPSIS_ranking_algorithm:
    """
    TOPSIS implementation for pre-aggregated district-level real estate data.

    This class expects pre-aggregated district data and uses ALL available columns
    for ranking (except district identifiers).
    """

    def __init__(self, df: pd.DataFrame, district_col: str = 'district_id'):
        """
        Initialize the TOPSIS class with pre-aggregated district data.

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
                        # Percentages and ratios - context dependent, default to benefit
                        return 'benefit'
                    else:
                        # Population counts - generally neutral, default to benefit
                        return 'benefit'
                elif 'district' in category:
                    continue

        # Safe default for unknown parameters
        return 'benefit'

    def _validate_user_input(self, user_input: List[Dict]) -> List[Dict]:
        """
        Validate and normalize user input format and content.
        Only validates user_input format, doesn't filter available columns.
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

            # Handle missing value
            if 'value' not in item or item['value'] in (None, ""):
                numeric_data = pd.to_numeric(self.df[item['parameter']], errors='coerce')
                mean_value = numeric_data.mean()
                if pd.isna(mean_value):
                    raise ValueError(f"Cannot calculate mean for parameter '{item['parameter']}'")
                normalized_item['value'] = mean_value
            else:
                if not isinstance(item['value'], (int, float)):
                    raise ValueError(f"Value in item {i} must be numeric")
                normalized_item['value'] = item['value']

            # Handle missing priority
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
        Prepare decision matrix using ALL available columns, not just user-specified ones.
        No aggregation needed since data is already at district level.
        """
        # Get all numeric columns except district identifiers
        exclude_cols = [self.district_col, 'district']  # Exclude district identifiers
        all_numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        available_columns = [col for col in all_numeric_cols if col not in exclude_cols]

        #Why listings_count is not included!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

        # Remove columns with no variation (constant values)
        varying_columns = []
        for col in available_columns:
            if self.df[col].nunique() > 1 or col == 'listings_count':  # Only include columns with variation
                varying_columns.append(col)

        if len(varying_columns) == 0:
            raise ValueError("No varying numeric columns found for analysis")
        print(f"Using {len(varying_columns)} columns for TOPSIS analysis")

        # Use pre-aggregated data as-is, set district_id as index
        aggregated_data = self.df.set_index(self.district_col)[varying_columns].copy()

        # Handle missing values
        if aggregated_data.isna().any().any():
            warnings.warn("Missing values detected in data. Using forward fill.")
            aggregated_data = aggregated_data.fillna(method='ffill').fillna(method='bfill')

        # Extract user preferences for weighting
        user_params = [item['parameter'] for item in user_input if item['parameter'] in varying_columns]
        user_priorities = [item['priority'] for item in user_input if item['parameter'] in varying_columns]

        # Create weights: user-specified parameters get their priority weights,
        # other parameters get minimal weight
        if len(user_params) > 0:
            # Calculate weights for user parameters
            user_weights = self._calculate_priority_weights(user_priorities)

            # Create full weight vector
            weights = np.ones(len(varying_columns)) * 0.01  # Minimal weight for non-user columns

            # Assign user weights
            total_user_weight = 0.8  # 80% of weight goes to user preferences
            for i, param in enumerate(user_params):
                if param in varying_columns:
                    param_idx = varying_columns.index(param)
                    weights[param_idx] = user_weights[i] * total_user_weight

            # Normalize remaining weight for other columns
            remaining_weight = 0.2  # 20% for other columns
            non_user_indices = [i for i, col in enumerate(varying_columns) if col not in user_params]
            if len(non_user_indices) > 0:
                weight_per_other = remaining_weight / len(non_user_indices)
                for idx in non_user_indices:
                    weights[idx] = weight_per_other

            # Normalize weights to sum to 1
            weights = weights / np.sum(weights)
        else:
            # No user parameters found, use equal weights
            weights = np.ones(len(varying_columns)) / len(varying_columns)

        # Determine cost/benefit types for ALL columns
        cost_benefit_types = []
        for col in varying_columns:
            # Check if this column was specified by user
            user_item = next((item for item in user_input if item['parameter'] == col), None)
            operator = user_item['operator'] if user_item else None

            cb_type = self._determine_cost_benefit_type(col, operator)
            cost_benefit_types.append(cb_type)

        return aggregated_data, varying_columns, weights, cost_benefit_types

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
                      include_details: bool = False) -> pd.DataFrame:
        """
        Main method to rank districts using TOPSIS algorithm.
        Uses ALL available numeric columns for comprehensive ranking.
        """
        try:
            # Validate user input
            normalized_user_input = self._validate_user_input(user_input)

            # Prepare decision matrix with ALL columns
            aggregated_data, all_columns, weights, cost_benefit_types = self._prepare_decision_matrix(normalized_user_input)

            # Handle single district case
            if len(aggregated_data) == 1:
                result = pd.DataFrame({
                    self.district_col: aggregated_data.index,
                    'topsis_score': [100.0],
                    'rank': [1]
                })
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

            # Add details if requested
            if include_details:
                # Add key parameter values for user-specified columns
                user_params = [item['parameter'] for item in normalized_user_input if item['parameter'] in all_columns]
                for param in user_params[:10]:  # Limit to first 10 to avoid too wide output
                    values = results[self.district_col].map(aggregated_data[param])
                    if pd.api.types.is_numeric_dtype(values.dtype):
                        results[param] = np.round(values, 2)
                    else:
                        results[param] = values

                # Store analysis details
                self.last_analysis_details = {
                    'total_columns_used': len(all_columns),
                    'user_specified_columns': len([item for item in normalized_user_input if item['parameter'] in all_columns]),
                    'cost_benefit_classification': pd.DataFrame({
                        'parameter': all_columns,
                        'cost_benefit_type': cost_benefit_types,
                        'weight': weights
                    }),
                    'positive_ideal': positive_ideal,
                    'negative_ideal': negative_ideal
                }

            return results

        except Exception as e:
            raise RuntimeError(f"TOPSIS calculation failed: {str(e)}") from e

    def explain_analysis(self) -> Dict:
        """
        Explain the analysis setup and column classifications.
        """
        if not hasattr(self, 'last_analysis_details'):
            return {"error": "No analysis has been run yet. Call rank_districts() first."}

        return self.last_analysis_details



