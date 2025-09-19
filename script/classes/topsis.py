import pandas as pd
import numpy as np
from typing import List, Dict, Tuple, Optional, Union
import warnings


class TOPSIS_ranking_algorithm:
    """
    Advanced TOPSIS implementation for real estate district ranking.

    This class provides dynamic cost/benefit assignment based on user operators
    and intelligent column type classification for real estate data.

    Attributes:
        df (pd.DataFrame): Pre-filtered dataframe containing relevant apartments
        district_col (str): Column name containing district identifiers
        column_categories (Dict): Predefined column categories for cost/benefit assignment

    Example:
        >>> user_input = [
        ...     {"priority": 1, "parameter": "price_euro", "value": 300, "operator": "<="},
        ...     {"priority": 2, "parameter": "number_of_rooms", "value": 2, "operator": ">="}
        ... ]
        >>> topsis = AdvancedTOPSIS(filtered_df)
        >>> results = topsis.rank_districts(user_input)
    """

    def __init__(self, df: pd.DataFrame, district_col: str = 'district_id'):
        """
        Initialize the AdvancedTOPSIS class.

        Args:
            df (pd.DataFrame): Pre-filtered dataframe containing apartment data
            district_col (str): Column name containing district identifiers

        Raises:
            TypeError: If df is not a pandas DataFrame
            ValueError: If district_col is not in df columns or df is empty
        """
        self._validate_input_data(df, district_col)

        self.df = df.copy()
        self.district_col = district_col

        # Define column categories for default cost/benefit assignment
        self.column_categories = {
            'district': ['district_id', 'district'],
            'price_cost': ['price', 'cost'],
            'count_benefit': ['count', 'number_of_rooms', 'surface_m2'],
            'distance_cost': ['dist', 'distance'],
            'density_benefit': ['density', 'ratio', 'per_'],
            'crime_cost': ['crime'],
            'area_benefit': ['area', 'space']
        }

        # Define valid operators
        self.valid_operators = ['<=', '>=', '==']

    def _validate_input_data(self, df: pd.DataFrame, district_col: str) -> None:
        """
        Validate input data and parameters.

        Args:
            df (pd.DataFrame): Input dataframe
            district_col (str): District column name

        Raises:
            TypeError: If df is not a pandas DataFrame
            ValueError: If validation fails
        """
        if not isinstance(df, pd.DataFrame):
            raise TypeError("Input 'df' must be a pandas DataFrame")

        if df.empty:
            raise ValueError("Input dataframe cannot be empty")

        if district_col not in df.columns:
            raise ValueError(f"District column '{district_col}' not found in dataframe columns")

        if df[district_col].isna().all():
            raise ValueError(f"District column '{district_col}' contains only NaN values")

    def _determine_cost_benefit_type(self, parameter: str, operator: str) -> str:
        """
        Determine if a parameter should be treated as cost or benefit criterion.

        This function implements the core logic for dynamic cost/benefit assignment:
        1. First checks operator override rules
        2. Falls back to column type defaults
        3. Uses safe default if no match found

        Args:
            parameter (str): Parameter/column name
            operator (str): Operator (<=, >=, ==)

        Returns:
            str: 'cost' or 'benefit'

        Example:
            >>> topsis._determine_cost_benefit_type('price_euro', '<=')
            'cost'
            >>> topsis._determine_cost_benefit_type('price_euro', '>=')
            'benefit'
        """
        # Operator-based override (highest priority)
        if operator == '<=':
            return 'cost'  # Lower values are better
        elif operator in ['>=', '==']:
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
                # District columns are not applicable for cost/benefit
                elif 'district' in category:
                    continue

        # Safe default for unknown parameters
        return 'benefit'

    def _validate_user_input(self, user_input: List[Dict]) -> None:
        """
        Validate user input format and content.

        Args:
            user_input (List[Dict]): User input list

        Raises:
            ValueError: If validation fails
        """
        if not isinstance(user_input, list) or len(user_input) == 0:
            raise ValueError("user_input must be a non-empty list")

        required_keys = {'priority', 'parameter', 'value', 'operator'}

        for i, item in enumerate(user_input):
            if not isinstance(item, dict):
                raise ValueError(f"Item {i} in user_input must be a dictionary")

            missing_keys = required_keys - set(item.keys())
            if missing_keys:
                raise ValueError(f"Item {i} missing required keys: {missing_keys}")

            # Validate operator
            if item['operator'] not in self.valid_operators:
                raise ValueError(f"Invalid operator '{item['operator']}' in item {i}. "
                               f"Valid operators: {self.valid_operators}")

            # Validate parameter exists in dataframe
            if item['parameter'] not in self.df.columns:
                raise ValueError(f"Parameter '{item['parameter']}' not found in dataframe columns")

            # Validate priority is positive integer
            if not isinstance(item['priority'], int) or item['priority'] <= 0:
                raise ValueError(f"Priority in item {i} must be a positive integer")

            # Validate value is numeric
            if not isinstance(item['value'], (int, float)):
                raise ValueError(f"Value in item {i} must be numeric")

    def _calculate_priority_weights(self, priorities: List[int]) -> np.ndarray:
        """
        Calculate normalized weights from priority levels.

        Priority 1 = highest importance, Priority 2 = lower importance, etc.
        Lower priority numbers get higher weights.

        Args:
            priorities (List[int]): List of priority levels (1 = highest, 2 = lower, etc.)

        Returns:
            np.ndarray: Normalized weights

        Example:
            >>> topsis._calculate_priority_weights([1, 2, 3])
            array([0.545, 0.364, 0.091])  # Priority 1 gets highest weight (0.545)
        """
        # Convert priorities to weights (Priority 1 = highest weight)
        max_priority = max(priorities)
        weights = np.array([max_priority - p + 1 for p in priorities], dtype=float)

        # Normalize to sum to 1
        return weights / np.sum(weights)

    def _prepare_decision_matrix(self, user_input: List[Dict]) -> Tuple[pd.DataFrame, List[str], np.ndarray, List[str]]:
        """
        Prepare decision matrix for TOPSIS algorithm.

        Args:
            user_input (List[Dict]): User input with parameters and preferences

        Returns:
            Tuple containing:
                - pd.DataFrame: Aggregated district data
                - List[str]: Parameter names
                - np.ndarray: Normalized weights
                - List[str]: Cost/benefit types for each parameter
        """
        # Extract parameters and aggregate district data
        parameters = [item['parameter'] for item in user_input]
        priorities = [item['priority'] for item in user_input]

        # Aggregate data by district - use appropriate aggregation for each column type
        if len(self.df[self.district_col].unique()) == len(self.df):
            # Already aggregated district-level data
            aggregated_data = self.df.set_index(self.district_col)[parameters].copy()
        else:
            # Need to aggregate listing-level data - use appropriate aggregation for each column type
            aggregation_methods = {}

            for col in parameters:
                col_lower = col.lower()

                # For discrete columns like number_of_rooms, use mode (most frequent value)
                if ('room' in col_lower or 'count' in col_lower or
                    col in ['number_of_rooms', 'floor'] or
                    self.df[col].dtype in ['int64', 'int32'] and self.df[col].nunique() < 20):
                    # Use mode for discrete/categorical variables
                    aggregation_methods[col] = lambda x: x.mode().iloc[0] if not x.mode().empty else x.median()
                else:
                    # Use mean for continuous variables (prices, distances, areas, etc.)
                    aggregation_methods[col] = 'mean'

            aggregated_data = self.df.groupby(self.district_col)[parameters].agg(aggregation_methods)

        # Handle missing values
        if aggregated_data.isna().any().any():
            warnings.warn("Missing values detected in aggregated data. Using forward fill.")
            aggregated_data = aggregated_data.fillna(method='ffill').fillna(method='bfill')

        # Calculate weights from priorities
        weights = self._calculate_priority_weights(priorities)

        # Determine cost/benefit types
        cost_benefit_types = []
        for item in user_input:
            cb_type = self._determine_cost_benefit_type(item['parameter'], item['operator'])
            cost_benefit_types.append(cb_type)

        return aggregated_data, parameters, weights, cost_benefit_types

    def _normalize_matrix(self, matrix: np.ndarray, method: str = 'vector') -> np.ndarray:
        """
        Normalize the decision matrix using specified method.

        Args:
            matrix (np.ndarray): Decision matrix
            method (str): Normalization method ('vector' or 'minmax')

        Returns:
            np.ndarray: Normalized matrix
        """
        if method == 'vector':
            # Vector normalization (Euclidean distance)
            normalized = np.zeros_like(matrix, dtype=float)
            for j in range(matrix.shape[1]):
                col_norm = np.sqrt(np.sum(matrix[:, j] ** 2))
                if col_norm > 0:
                    normalized[:, j] = matrix[:, j] / col_norm
                else:
                    normalized[:, j] = matrix[:, j]
            return normalized

        elif method == 'minmax':
            # Min-Max normalization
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
        """
        Calculate positive and negative ideal solutions.

        Args:
            weighted_matrix (np.ndarray): Weighted normalized matrix
            cost_benefit_types (List[str]): Cost/benefit types for each criterion

        Returns:
            Tuple[np.ndarray, np.ndarray]: Positive and negative ideal solutions
        """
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
        """
        Calculate Euclidean distances to ideal solutions.

        Args:
            weighted_matrix (np.ndarray): Weighted normalized matrix
            positive_ideal (np.ndarray): Positive ideal solution
            negative_ideal (np.ndarray): Negative ideal solution

        Returns:
            Tuple[np.ndarray, np.ndarray]: Distances to positive and negative ideals
        """
        # Calculate distances using vectorized operations
        dist_positive = np.sqrt(np.sum((weighted_matrix - positive_ideal) ** 2, axis=1))
        dist_negative = np.sqrt(np.sum((weighted_matrix - negative_ideal) ** 2, axis=1))

        return dist_positive, dist_negative

    def _calculate_closeness_coefficient(self, dist_positive: np.ndarray,
                                       dist_negative: np.ndarray) -> np.ndarray:
        """
        Calculate relative closeness coefficient.

        Args:
            dist_positive (np.ndarray): Distances to positive ideal
            dist_negative (np.ndarray): Distances to negative ideal

        Returns:
            np.ndarray: Closeness coefficients
        """
        # Avoid division by zero
        denominator = dist_positive + dist_negative
        closeness = np.where(denominator > 0,
                           dist_negative / denominator,
                           0.5)  # Default to neutral score

        return closeness

    def _apply_confidence_weighting(self, results: pd.DataFrame, aggregated_data: pd.DataFrame) -> pd.DataFrame:
        """
        Apply confidence weighting based on listings count if available.

        Uses sqrt-based confidence weighting to adjust TOPSIS scores based on
        the number of apartments per district. Districts with more apartments
        get higher confidence weights.

        Args:
            results (pd.DataFrame): TOPSIS results dataframe
            aggregated_data (pd.DataFrame): Aggregated district data

        Returns:
            pd.DataFrame: Results with confidence weighting applied
        """
        # Calculate listings count per district from the data
        listings_count = self.df.groupby(self.district_col).size()

        # Create a mapping from district to listings count
        district_listings = {}
        for district_id in aggregated_data.index:
            district_listings[district_id] = listings_count.get(district_id, 1)

        # Add listings count to results
        results['listings_count'] = results[self.district_col].map(district_listings)

        # Calculate sqrt-based confidence weights
        max_sqrt = np.max(np.sqrt(results['listings_count']))
        confidence_weights = np.sqrt(results['listings_count']) / max_sqrt

        # Apply confidence weighting to TOPSIS scores
        original_scores = results['topsis_score'].copy()
        results['topsis_score'] = (original_scores * confidence_weights).round(2)

        # Re-rank based on confidence-adjusted scores
        results = results.sort_values('topsis_score', ascending=False).reset_index(drop=True)
        results['rank'] = range(1, len(results) + 1)

        # Remove listings_count from final results (internal calculation only)
        if 'listings_count' in results.columns:
            results = results.drop('listings_count', axis=1)

        return results

    def rank_districts(self, user_input: List[Dict],
                      normalization_method: str = 'vector',
                      include_details: bool = False,
                      apply_confidence_weighting: bool = True) -> pd.DataFrame:
        """
        Main method to rank districts using TOPSIS algorithm with optional confidence weighting.

        Args:
            user_input (List[Dict]): User preferences with operators
            normalization_method (str): Normalization method ('vector' or 'minmax')
            include_details (bool): Whether to include detailed intermediate results
            apply_confidence_weighting (bool): Whether to apply confidence weighting based on
                                             listings count (if available)

        Returns:
            pd.DataFrame: Ranked districts with scores and optional confidence weighting

        Raises:
            ValueError: If input validation fails
            RuntimeError: If TOPSIS calculation fails

        Example:
            >>> user_input = [
            ...     {"priority": 1, "parameter": "price_euro", "value": 300, "operator": "<="},
            ...     {"priority": 2, "parameter": "number_of_rooms", "value": 2, "operator": ">="}
            ... ]
            >>> results = topsis.rank_districts(user_input)
            >>> # With confidence weighting disabled:
            >>> results = topsis.rank_districts(user_input, apply_confidence_weighting=False)
        """
        try:
            # Validate input
            self._validate_user_input(user_input)

            # Prepare decision matrix
            aggregated_data, parameters, weights, cost_benefit_types = self._prepare_decision_matrix(user_input)

            # Handle single district case
            if len(aggregated_data) == 1:
                result = pd.DataFrame({
                    self.district_col: aggregated_data.index,
                    'topsis_score': [100.0],
                    'rank': [1]
                })

                # Add parameter values if requested with proper rounding
                if include_details:
                    for param in parameters:
                        value = aggregated_data[param].values[0]
                        if pd.api.types.is_numeric_dtype(type(value)):
                            result[param] = [round(value, 2)]
                        else:
                            result[param] = [value]

                return result

            # Extract decision matrix
            decision_matrix = aggregated_data.values

            # Step 1: Normalize decision matrix
            normalized_matrix = self._normalize_matrix(decision_matrix, normalization_method)

            # Step 2: Apply weights
            weighted_matrix = normalized_matrix * weights

            # Step 3: Calculate ideal solutions
            positive_ideal, negative_ideal = self._calculate_ideal_solutions(
                weighted_matrix, cost_benefit_types)

            # Step 4: Calculate distances
            dist_positive, dist_negative = self._calculate_distances(
                weighted_matrix, positive_ideal, negative_ideal)

            # Step 5: Calculate closeness coefficient
            closeness_scores = self._calculate_closeness_coefficient(dist_positive, dist_negative)

            # Step 6: Create results dataframe
            results = pd.DataFrame({
                self.district_col: aggregated_data.index,
                'topsis_score': np.round(closeness_scores * 100, 2)  # Convert to percentage and round to 2 decimals
            })

            # Sort by score (descending) and add rank
            results = results.sort_values('topsis_score', ascending=False).reset_index(drop=True)
            results['rank'] = range(1, len(results) + 1)

            # Step 7: Apply confidence weighting if requested and available
            if apply_confidence_weighting:
                results = self._apply_confidence_weighting(results, aggregated_data)

            # Add parameter values and details if requested
            if include_details:
                # Add original parameter values with proper rounding
                for param in parameters:
                    values = results[self.district_col].map(aggregated_data[param])
                    if pd.api.types.is_numeric_dtype(values.dtype):
                        results[param] = np.round(values, 2)
                    else:
                        results[param] = values

                # Add cost/benefit classification
                cost_benefit_info = pd.DataFrame({
                    'parameter': parameters,
                    'cost_benefit_type': cost_benefit_types,
                    'weight': weights,
                    'operator': [item['operator'] for item in user_input]
                })

                # Store as attribute for inspection
                self.last_analysis_details = {
                    'cost_benefit_classification': cost_benefit_info,
                    'positive_ideal': positive_ideal,
                    'negative_ideal': negative_ideal,
                    'normalized_matrix': normalized_matrix,
                    'weighted_matrix': weighted_matrix
                }

            return results

        except Exception as e:
            raise RuntimeError(f"TOPSIS calculation failed: {str(e)}") from e

    def explain_cost_benefit_logic(self, user_input: List[Dict]) -> pd.DataFrame:
        """
        Explain the cost/benefit assignment logic for given user input.

        Args:
            user_input (List[Dict]): User preferences

        Returns:
            pd.DataFrame: Explanation of cost/benefit assignments
        """
        self._validate_user_input(user_input)

        explanations = []
        for item in user_input:
            parameter = item['parameter']
            operator = item['operator']

            # Determine assignment and reason
            cb_type = self._determine_cost_benefit_type(parameter, operator)

            # Determine reason
            if operator == '<=':
                reason = "Operator '<=' indicates lower values are preferred (cost criterion)"
            elif operator in ['>=', '==']:
                reason = "Operator '>=/==' indicates higher values are preferred (benefit criterion)"
            else:
                # Check column type
                parameter_lower = parameter.lower()
                reason = "Default assignment based on column type: "

                found_category = None
                for category, keywords in self.column_categories.items():
                    if any(keyword.lower() in parameter_lower for keyword in keywords):
                        found_category = category
                        break

                if found_category:
                    if 'cost' in found_category:
                        reason += f"'{found_category}' category (cost)"
                    elif 'benefit' in found_category:
                        reason += f"'{found_category}' category (benefit)"
                    else:
                        reason += f"'{found_category}' category (not applicable)"
                else:
                    reason += "unknown column type, defaulting to benefit"

            explanations.append({
                'parameter': parameter,
                'operator': operator,
                'priority': item['priority'],
                'assigned_type': cb_type,
                'reason': reason
            })

        return pd.DataFrame(explanations)

    def get_column_statistics(self) -> pd.DataFrame:
        """
        Get statistical summary of available columns for analysis.

        Returns:
            pd.DataFrame: Column statistics and classifications
        """
        stats = []
        numeric_columns = self.df.select_dtypes(include=[np.number]).columns

        for col in numeric_columns:
            if col == self.district_col:
                continue

            # Classify column
            default_type = self._determine_cost_benefit_type(col, '>=')  # Use >= as neutral

            # Get basic statistics
            col_stats = {
                'column': col,
                'data_type': str(self.df[col].dtype),
                'non_null_count': self.df[col].count(),
                'mean': self.df[col].mean(),
                'std': self.df[col].std(),
                'min': self.df[col].min(),
                'max': self.df[col].max(),
                'default_cost_benefit': default_type
            }

            stats.append(col_stats)

        return pd.DataFrame(stats)

    def validate_data_quality(self) -> Dict[str, Union[bool, List[str], Dict]]:
        """
        Validate data quality and return detailed report.

        Returns:
            Dict: Data quality report
        """
        report = {
            'is_valid': True,
            'warnings': [],
            'errors': [],
            'statistics': {}
        }

        # Check for missing values
        missing_data = self.df.isnull().sum()
        if missing_data.any():
            missing_cols = missing_data[missing_data > 0].to_dict()
            report['warnings'].append(f"Missing values found in columns: {missing_cols}")

        # Check for duplicate districts
        district_counts = self.df[self.district_col].value_counts()
        if district_counts.max() > 1:
            report['statistics']['districts_with_duplicates'] = (district_counts > 1).sum()

        # Check for numeric columns
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        if len(numeric_cols) < 2:
            report['errors'].append("Insufficient numeric columns for TOPSIS analysis (minimum 2 required)")
            report['is_valid'] = False

        # Check for constant columns
        constant_cols = []
        for col in numeric_cols:
            if self.df[col].nunique() <= 1:
                constant_cols.append(col)

        if constant_cols:
            report['warnings'].append(f"Constant columns detected (no variation): {constant_cols}")

        # Basic statistics
        report['statistics'].update({
            'total_rows': len(self.df),
            'total_districts': self.df[self.district_col].nunique(),
            'numeric_columns': len(numeric_cols),
            'missing_values_total': missing_data.sum()
        })

        return report

# Example usage and demonstration
if __name__ == "__main__":
    # Example usage with simulated data
    print("TOPSIS_ranking_algorithm Class - Example Usage")
    print("=" * 50)
    alternative_filtered_df = pd.read_csv('data_droped_streets.csv')
    # Initialize TOPSIS
    topsis = TOPSIS_ranking_algorithm(alternative_filtered_df)
    alternative_user_input =[
        {'parameter': 'number_of_rooms', 'value': 3, 'operator': '>=', 'priority': 3},
        {'parameter': 'price_euro', 'value': 500, 'operator': '<=', 'priority': 2},
        {'parameter': 'surface_m2', 'value': 50, 'operator': '>=', 'priority': 3}
    ]
    # Explain cost/benefit logic
    print("Cost/Benefit Assignment Logic:")
    explanation = topsis.explain_cost_benefit_logic(alternative_user_input)
    print(explanation.to_string(index=False))
    print()

    # Rank districts
    print("District Rankings:")
    results = topsis.rank_districts(alternative_user_input, include_details=True)
    print(results.to_string(index=False))
    print()

    # Data quality report
    print("Data Quality Report:")
    quality_report = topsis.validate_data_quality()
    print(f"Data is valid: {quality_report['is_valid']}")
    if quality_report['warnings']:
        print(f"Warnings: {quality_report['warnings']}")
    print(f"Statistics: {quality_report['statistics']}")