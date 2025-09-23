import pandas as pd
import os
from pprint import pprint

# ===================================================================
# THE FINAL, COMPLETE FeatureRelaxation CLASS
# ===================================================================


class FeatureRelaxation:
    def __init__(self, dataset, target_threshold=20, relaxation_step=5, max_relaxation=1000):
        if not isinstance(dataset, pd.DataFrame):
            raise TypeError("Dataset must be a pandas DataFrame.")
        self.dataset = dataset
        self.target_threshold = target_threshold
        self.relaxation_step = relaxation_step
        self.max_relaxation = max_relaxation

    def calculate_smart_max_relaxation(self, user_input, safety_margin=2.0):
        """
        Calculate intelligent max_relaxation based on data statistics and user input.

        Args:
            user_input: List of user search criteria
            safety_margin: Safety buffer multiplier (default 2.0 = 100% buffer)

        Returns:
            int: Recommended max_relaxation percentage
        """
        print("🧮 Calculating smart max relaxation based on data statistics...")

        max_factor_needed = 1.0

        for item in user_input:
            parameter = item.get('parameter')
            user_value = item.get('value')
            operator = item.get('operator', '<=')

            if not parameter or user_value is None or parameter not in self.dataset.columns:
                continue

            try:
                user_value = float(user_value)
                # Skip NaN values
                if pd.isna(user_value):
                    print(f"    Skipping {parameter}: NaN value detected")
                    continue
            except (ValueError, TypeError):
                continue

            # Get column statistics
            column_data = pd.to_numeric(self.dataset[parameter], errors='coerce').dropna()
            if len(column_data) == 0:
                continue

            print(f"  📊 Analyzing {parameter}: user={user_value}, range={column_data.min():.0f}-{column_data.max():.0f}")

            # Calculate required factor
            factor_needed = 1.0

            if operator in ['<=', '<']:
                # User wants values BELOW their limit
                current_matches = len(column_data[column_data <= user_value])

                if current_matches < self.target_threshold:
                    # For combined constraints, we need more aggressive relaxation
                    # Use a larger sample (e.g., 50 results) to account for other constraints reducing the pool
                    extended_target = max(self.target_threshold, 50)  # Use larger target
                    sorted_values = column_data.sort_values()
                    if len(sorted_values) >= extended_target:
                        target_value = sorted_values.iloc[extended_target - 1]  # Take 50th cheapest instead of 20th
                        if user_value > 0:
                            factor_needed = target_value / user_value
                        else:
                            factor_needed = 10.0
                        print(f"    Need to relax to {target_value:.0f} (factor: {factor_needed:.2f}x for {extended_target} results)")

            elif operator in ['>=', '>']:
                # User wants values ABOVE their limit
                current_matches = len(column_data[column_data >= user_value])

                if current_matches < self.target_threshold:
                    # For combined constraints, we need more aggressive relaxation
                    extended_target = max(self.target_threshold, 50)  # Use larger target
                    sorted_values = column_data.sort_values(ascending=False)
                    if len(sorted_values) >= extended_target:
                        target_value = sorted_values.iloc[extended_target - 1]
                        if target_value > 0:
                            factor_needed = user_value / target_value
                        else:
                            factor_needed = 2.0
                        print(f"    Need to relax to {target_value:.0f} (factor: {factor_needed:.2f}x for {extended_target} results)")

            max_factor_needed = max(max_factor_needed, factor_needed)

        # Apply enhanced safety margin for multiple constraints
        valid_constraints = [item for item in user_input if item.get('parameter') and item.get('value') is not None and not (isinstance(item.get('value'), float) and pd.isna(item.get('value')))]
        constraint_count = len(valid_constraints)
        print(f"  📊 Valid constraints detected: {constraint_count} parameters")

        # Increase safety margin based on number of constraints and target threshold
        if constraint_count >= 2:
            # More aggressive safety margin for combined constraints
            safety_margin = max(safety_margin, 4.0)  # 300% buffer for multiple constraints
            print(f"    Multiple constraints detected: using aggressive safety margin {safety_margin:.1f}x")
            print(f"    Reason: Combined constraints require higher relaxation than individual ones")

        # Convert to percentage with safety margin
        relaxation_percentage = (max_factor_needed - 1.0) * 100 * safety_margin
        relaxation_percentage = max(300, min(relaxation_percentage, 2000))  # Between 300% and 2000%

        smart_max_relaxation = int(relaxation_percentage)
        print(f"  🎯 Smart max_relaxation calculated: {smart_max_relaxation}% (factor: {max_factor_needed:.2f}x, safety: {safety_margin:.1f}x)")

        return smart_max_relaxation

    def get_relaxed_search_with_smart_factor(self, user_input):
        """
        Enhanced version that automatically calculates smart max_relaxation before processing.

        Args:
            user_input: List of user search criteria

        Returns:
            Tuple: (filtered_dataframe, alternative_user_input, summary)
        """
        # First calculate and set smart max_relaxation
        original_max_relaxation = self.max_relaxation
        smart_max_relaxation = self.calculate_smart_max_relaxation(user_input)

        # Use the higher value between original and calculated
        self.max_relaxation = max(original_max_relaxation, smart_max_relaxation)

        # Also temporarily increase target_threshold to ensure we get enough results
        original_target_threshold = self.target_threshold
        enhanced_target_threshold = max(self.target_threshold, 20)  # Ensure at least 20 results
        self.target_threshold = enhanced_target_threshold

        print(f"  🔄 Using max_relaxation: {self.max_relaxation}% (original: {original_max_relaxation}%, calculated: {smart_max_relaxation}%)")
        print(f"  🔄 Using target_threshold: {self.target_threshold} (original: {original_target_threshold})")

        # Call original method with enhanced parameters
        result = self.get_relaxed_search(user_input)

        # Restore original settings
        self.target_threshold = original_target_threshold

        # Restore original max_relaxation for future calls if needed
        # self.max_relaxation = original_max_relaxation

        return result

    def get_relaxed_search_complex(self, user_input):
        """
        Alternative method with complex relaxation.
        Used as a replacement for the main method when handling problems with multiple filters.
        """

        # Check number of results at the start
        initial_df = self._filter_dataframe(user_input)
        initial_count = len(initial_df)
        
        print(f"🔍 Check on start: {initial_count} there are no listings")
        
        if initial_count >= self.target_threshold:
            print(f"✅ Enough results ({initial_count} >= {self.target_threshold}), no need in relaxation")
            # Standard answer
            summary = "Your search query did not require changes and was executed as is."
            return initial_df, user_input, summary
        
        # Применяем итеративную комплексную релаксацию
        # Apply negativ complex relaxation
        print(f"⚠️ Not enough results ({initial_count} < {self.target_threshold})")
        return self._apply_iterative_complex_relaxation(user_input)

    def _filter_dataframe(self, filters):
        df = self.dataset.copy()
        for f in filters:
            parameter, operator, value = f['parameter'], f['operator'], f['value']
            if parameter not in df.columns: continue
            mask = pd.Series([True] * len(df), index=df.index)
            if operator == '==' and isinstance(value, dict) and 'min' in value:
                mask = (df[parameter] >= value['min']) & (df[parameter] <= value['max'])
            elif operator == '<=': mask = df[parameter] <= value
            elif operator == '<': mask = df[parameter] < value
            elif operator == '>=': mask = df[parameter] >= value
            elif operator == '>': mask = df[parameter] > value
            elif operator == '==': mask = df[parameter] == value
            df = df[mask]
        return df

    # ===================================================================
    # COST-BENEFIT ANALYSIS METHODS (Legacy - kept for compatibility)
    # ===================================================================

    def _process_features(self, user_input):
        temp_batch_results = []
        for feature in user_input:
            temp_analysis = {'feature': feature}
            temp_batch_results.append({'analysis': temp_analysis, 'relaxed_value': feature['value']})
        initial_count = self._get_combined_listing_count(temp_batch_results)

        if initial_count >= self.target_threshold:
            processed_features = [self._create_no_relaxation_result(f) for f in user_input]
            for f in processed_features: f['final_count'] = initial_count
            return {'processed_features': processed_features, 'strategy_used': 'no_problematic_features'}

        feature_analysis, problematic_features = [], []
        for feature in user_input:
            analysis = {'feature': feature, 'cost_benefit_info': self._determine_cost_benefit_by_operator(feature), 'feature_stats': self._calculate_feature_statistics(feature)}
            is_extreme = analysis['feature_stats']['is_problematic']
            is_exact_low = (feature['operator'] == '==')
            analysis['is_problematic'] = (initial_count < self.target_threshold) and (is_extreme or is_exact_low)
            feature_analysis.append(analysis)
            if analysis['is_problematic']: problematic_features.append(analysis)

        if not problematic_features:
            strategy = "no_problematic_features_but_low_count"
            processed_features = [self._create_no_relaxation_result(f['feature']) for f in feature_analysis]
        elif len(problematic_features) == 1:
            strategy = "single_feature_relaxation"
            processed_features = self._process_single_problem_feature(feature_analysis, user_input)
        else:
            strategy = "multiple_feature_coordination"
            processed_features = self._process_multiple_problem_features(feature_analysis, problematic_features)

        return {'processed_features': processed_features, 'strategy_used': strategy}

    def _process_single_problem_feature(self, feature_analysis, user_input):
        processed_features = []
        for analysis in feature_analysis:
            if analysis['is_problematic']:
                result = self._apply_relaxation_loop(analysis, user_input)
            else:
                result = self._create_no_relaxation_result(analysis['feature'])
            processed_features.append(result)
        return processed_features

    def _process_multiple_problem_features(self, feature_analysis, problematic_features):
        problematic_features.sort(key=lambda x: self._calculate_severity_score(x['feature_stats']['percentile']))
        return self._apply_coordinated_relaxation(feature_analysis, problematic_features)

    def _get_listing_count(self, feature, test_value):
        parameter, operator = feature['parameter'], feature['operator']
        if parameter not in self.dataset.columns: return 0
        df = self.dataset
        if operator == '==' and isinstance(test_value, dict) and 'min' in test_value:
            mask = (df[parameter] >= test_value['min']) & (df[parameter] <= test_value['max'])
        elif operator == '<=': mask = df[parameter] <= test_value
        elif operator == '<': mask = df[parameter] < test_value
        elif operator == '>=': mask = df[parameter] >= test_value
        elif operator == '>': mask = df[parameter] > test_value
        elif operator == '==': mask = df[parameter] == test_value
        else: return 0
        return int(mask.sum())

    def _get_combined_listing_count(self, batch_results):
        if not batch_results: return 0
        combined_mask = pd.Series([True] * len(self.dataset), index=self.dataset.index)
        for result in batch_results:
            feature = result['analysis']['feature']
            parameter, operator, relaxed_value = feature['parameter'], feature['operator'], result['relaxed_value']
            if parameter not in self.dataset.columns: return 0
            if operator == '==' and isinstance(relaxed_value, dict) and 'min' in relaxed_value:
                current_mask = (self.dataset[parameter] >= relaxed_value['min']) & (self.dataset[parameter] <= relaxed_value['max'])
            elif operator == '<=': current_mask = self.dataset[parameter] <= relaxed_value
            elif operator == '<': current_mask = self.dataset[parameter] < relaxed_value
            elif operator == '>=': current_mask = self.dataset[parameter] >= relaxed_value
            elif operator == '>': current_mask = self.dataset[parameter] > relaxed_value
            elif operator == '==': current_mask = self.dataset[parameter] == relaxed_value
            else: current_mask = pd.Series([False] * len(self.dataset), index=self.dataset.index)
            combined_mask &= current_mask
        return int(combined_mask.sum())

    def _determine_cost_benefit_by_operator(self, feature):
        """
        Determine cost/benefit type using two-stage logic:
        1. First: Analyze parameter name semantics
        2. Second: Apply operator-based corrections

        This approach provides more intelligent cost/benefit classification
        compared to pure operator-based logic.
        """
        operator, parameter = feature['operator'], feature['parameter']
        parameter_lower = parameter.lower()

        # Stage 1: Determine default type based on parameter name semantics
        default_type = self._classify_parameter_by_name(parameter_lower)

        # Stage 2: Apply operator-based corrections if needed
        final_type, direction, reasoning = self._apply_operator_corrections(
            default_type, operator, parameter, parameter_lower
        )

        return {
            'type': final_type,
            'direction': direction,
            'reasoning': reasoning,
            'default_from_name': default_type,
            'operator_based_classification': True
        }

    def _classify_parameter_by_name(self, parameter_lower):
        """
        Classify parameter as cost/benefit based on name semantics.

        Returns:
            str: 'cost', 'benefit', or 'neutral'
        """
        # Cost indicators (lower is better)
        cost_keywords = [
            'price', 'cost', 'rent',
            'crime', 'theft', 'assault', 'robbery', 'drug', 'violence',
            'dist', 'distance', 'nearest_dist',
            'danger', 'pollution', 'noise'
        ]

        # Benefit indicators (higher is better)
        benefit_keywords = [
            'room', 'surface', 'area', 'space', 'living',
            'count', 'number', 'total', 'avg', 'median',
            'school', 'hospital', 'university', 'park', 'green',
            'transport', 'stop', 'station', 'accessibility',
            'density', 'ratio', 'per_', 'within',
            'population', 'bed', 'student', 'teacher',
            'venue', 'restaurant', 'bar', 'cafe',
            'bank', 'atm', 'pool', 'playground'
        ]

        # Check for cost indicators
        for keyword in cost_keywords:
            if keyword in parameter_lower:
                return 'cost'

        # Check for benefit indicators
        for keyword in benefit_keywords:
            if keyword in parameter_lower:
                return 'benefit'

        # Default for unknown parameters
        return 'neutral'

    def _apply_operator_corrections(self, default_type, operator, parameter, parameter_lower):
        """
        Apply operator-based corrections to the default type classification.

        Args:
            default_type: 'cost', 'benefit', or 'neutral' from name analysis
            operator: User's operator (<=, >=, ==, <, >)
            parameter: Original parameter name
            parameter_lower: Lowercase parameter name

        Returns:
            tuple: (final_type, direction, reasoning)
        """
        if operator == '==':
            return ('exact_match', 'range_expansion',
                   f"Operator '{operator}' indicates exact {parameter} match, relaxing by range expansion")

        # Operator-based type determination
        if operator in ['<=', '<']:
            operator_suggests = 'cost'  # User wants lower values
            direction_for_cost = 'increase'  # Relax by allowing higher values
        elif operator in ['>=', '>']:
            operator_suggests = 'benefit'  # User wants higher values
            direction_for_benefit = 'decrease'  # Relax by allowing lower values
        else:
            return ('unknown', 'increase',
                   f"Unknown operator '{operator}', defaulting to increase relaxation")

        # Determine final type and direction
        if default_type == 'neutral':
            # No semantic info, use operator logic
            if operator in ['<=', '<']:
                return ('cost', 'increase',
                       f"Parameter '{parameter}' classified as cost-type based on '{operator}' operator (no semantic info available)")
            else:
                return ('benefit', 'decrease',
                       f"Parameter '{parameter}' classified as benefit-type based on '{operator}' operator (no semantic info available)")

        elif default_type == operator_suggests:
            # Semantic and operator agree
            if default_type == 'cost':
                return ('cost', 'increase',
                       f"Parameter '{parameter}' is cost-type (name semantics) with '{operator}' operator - relaxing by increasing maximum")
            else:
                return ('benefit', 'decrease',
                       f"Parameter '{parameter}' is benefit-type (name semantics) with '{operator}' operator - relaxing by decreasing minimum")

        else:
            # Semantic and operator disagree - this is interesting case!
            if default_type == 'cost' and operator in ['>=', '>']:
                # User wants high price/crime (unusual but possible)
                return ('benefit', 'decrease',
                       f"Parameter '{parameter}' is typically cost-type, but '{operator}' operator suggests user wants higher values - treating as benefit")
            elif default_type == 'benefit' and operator in ['<=', '<']:
                # User wants low room count/area (budget constraints)
                return ('cost', 'increase',
                       f"Parameter '{parameter}' is typically benefit-type, but '{operator}' operator suggests user wants lower values - treating as cost")
            else:
                # Fallback to operator logic
                if operator in ['<=', '<']:
                    return ('cost', 'increase',
                           f"Parameter '{parameter}' semantic-operator mismatch, using operator '{operator}' logic as cost-type")
                else:
                    return ('benefit', 'decrease',
                           f"Parameter '{parameter}' semantic-operator mismatch, using operator '{operator}' logic as benefit-type")

    def _calculate_feature_statistics(self, feature):
        parameter, value = feature['parameter'], feature['value']
        if parameter not in self.dataset.columns:
            return {'percentile': None, 'is_problematic': True, 'reason': f"Parameter '{parameter}' not found in dataset."}
        numeric_values = pd.to_numeric(self.dataset[parameter], errors='coerce').dropna().sort_values().tolist()
        if not numeric_values:
            return {'percentile': None, 'is_problematic': True, 'reason': f"No numeric data available for parameter '{parameter}'"}
        try:
            user_value_numeric = float(value)
            percentile = self._calculate_percentile(user_value_numeric, numeric_values)
        except (ValueError, TypeError):
            return {'percentile': None, 'is_problematic': True, 'reason': f"User value '{value}' is not numeric for parameter '{parameter}'"}
        is_problematic = percentile < 20 or percentile > 80
        return {'percentile': percentile, 'is_problematic': is_problematic, 'min_value': min(numeric_values), 'max_value': max(numeric_values), 'median_value': numeric_values[len(numeric_values) // 2], 'percentile_20': numeric_values[int(len(numeric_values) * 0.2)], 'percentile_80': numeric_values[int(len(numeric_values) * 0.8)], 'reason': f"User value {value} falls at {percentile:.1f} percentile ({'problematic' if is_problematic else 'normal'})"}

    def _calculate_percentile(self, value, sorted_values):
        if not sorted_values: return 0
        count_below = sum(1 for v in sorted_values if v < value)
        count_equal = sum(1 for v in sorted_values if v == value)
        return min(100, max(0, (count_below + 0.5 * count_equal) / len(sorted_values) * 100))

    def _create_no_relaxation_result(self, feature):
        return {'priority': feature['priority'], 'parameter': feature['parameter'], 'value': feature['value'], 'operator': feature['operator'], 'alternative_value': feature['value'], 'relaxation_applied': 0, 'relaxation_reason': 'Feature not problematic', 'final_count': None, 'relaxation_successful': True, 'strategy_used': 'no_relaxation_needed'}

    def _calculate_severity_score(self, percentile):
        """Calculate severity score based on percentile position."""
        if percentile is None: 
            return 100
        if percentile < 20: 
            return 20 - percentile
        elif percentile > 80: 
            return percentile - 80
        return 0

    def _process_single_problem_feature(self, feature_analysis, user_input):
        """
        Process single problematic feature using new relaxation algorithm.
        Maintains original interface but uses modern implementation.
        """
        # Extract features from analysis objects
        features = [analysis['feature'] for analysis in feature_analysis]
        
        # Use new algorithm
        filtered_df, relaxed_input, summary = self.get_relaxed_search(features)
        
        # Convert results to expected format
        processed_features = []
        for i, analysis in enumerate(feature_analysis):
            feature = analysis['feature']
            
            # Create result in expected format
            if i < len(relaxed_input):
                relaxed_feature = relaxed_input[i]
                result = {
                    'priority': feature['priority'],
                    'parameter': feature['parameter'], 
                    'value': feature['value'],
                    'operator': feature['operator'],
                    'alternative_value': relaxed_feature['value'],
                    'relaxation_applied': self._calculate_relaxation_percentage(feature['value'], relaxed_feature['value']),
                    'relaxation_reason': summary,
                    'final_count': len(filtered_df),
                    'relaxation_successful': len(filtered_df) >= self.target_threshold,
                    'strategy_used': 'iterative_complex_relaxation'
                }
            else:
                result = self._create_no_relaxation_result(feature)
                
            processed_features.append(result)
            
        return processed_features

    def _process_multiple_problem_features(self, feature_analysis, problematic_features):
        """
        Process multiple problematic features using new relaxation algorithm.
        Maintains original interface but uses modern implementation.
        """
        # Extract all features 
        all_features = [analysis['feature'] for analysis in feature_analysis]
        
        # Use new algorithm
        filtered_df, relaxed_input, summary = self.get_relaxed_search(all_features)
        
        # Convert results to expected format
        processed_features = []
        
        # Add non-problematic features first
        for analysis in feature_analysis:
            if not analysis.get('is_problematic', False):
                result = self._create_no_relaxation_result(analysis['feature'])
                result['final_count'] = len(filtered_df)
                processed_features.append(result)
        
        # Add problematic features with relaxation
        for analysis in [a for a in feature_analysis if a.get('is_problematic', False)]:
            feature = analysis['feature']
            
            # Find corresponding relaxed feature
            relaxed_feature = next((rf for rf in relaxed_input if rf['parameter'] == feature['parameter']), feature)
            
            result = {
                'priority': feature['priority'],
                'parameter': feature['parameter'],
                'value': feature['value'],
                'operator': feature['operator'],
                'alternative_value': relaxed_feature['value'],
                'relaxation_applied': self._calculate_relaxation_percentage(feature['value'], relaxed_feature['value']),
                'relaxation_direction': analysis['cost_benefit_info'].get('direction', 'auto_detected'),
                'relaxation_reason': summary,
                'cost_benefit_info': analysis.get('cost_benefit_info', {}),
                'feature_stats': analysis.get('feature_stats', {}),
                'final_count': len(filtered_df),
                'relaxation_successful': len(filtered_df) >= self.target_threshold,
                'strategy_used': 'iterative_complex_relaxation'
            }
            processed_features.append(result)
            
        return processed_features

    def _apply_relaxation_loop(self, analysis, user_input):
        """
        Apply relaxation to single feature using new algorithm.
        Maintains original interface but uses modern implementation.
        """
        feature = analysis['feature']
        
        # Use new algorithm for single feature
        filtered_df, relaxed_input, summary = self.get_relaxed_search([feature])
        
        # Create result in expected format
        if relaxed_input:
            relaxed_feature = relaxed_input[0]
            result = {
                'priority': feature['priority'],
                'parameter': feature['parameter'],
                'value': feature['value'],
                'operator': feature['operator'], 
                'alternative_value': relaxed_feature['value'],
                'relaxation_applied': self._calculate_relaxation_percentage(feature['value'], relaxed_feature['value']),
                'relaxation_direction': analysis['cost_benefit_info'].get('direction', 'auto_detected'),
                'relaxation_reason': summary,
                'cost_benefit_info': analysis.get('cost_benefit_info', {}),
                'feature_stats': analysis.get('feature_stats', {}),
                'relaxation_log': [{'note': f'Applied iterative complex relaxation: {summary}'}],
                'final_count': len(filtered_df),
                'relaxation_successful': len(filtered_df) >= self.target_threshold,
                'strategy_used': 'iterative_complex_relaxation'
            }
        else:
            result = self._create_no_relaxation_result(feature)
            
        return result

    def _apply_coordinated_relaxation(self, feature_analysis, problematic_features):
        """
        Apply coordinated relaxation using new algorithm.
        Maintains original interface but uses modern implementation.
        """
        # Use the multiple features method since it handles coordination
        return self._process_multiple_problem_features(feature_analysis, problematic_features)

    def _calculate_relaxation_percentage(self, original_value, relaxed_value):
        """Helper method to calculate relaxation percentage for compatibility."""
        try:
            if isinstance(relaxed_value, dict):
                return 'range_expansion'
            
            original = float(original_value)
            relaxed = float(relaxed_value)
            
            if original == 0:
                return 'N/A'
                
            if relaxed > original:
                percentage = ((relaxed - original) / original) * 100
            else:
                percentage = ((original - relaxed) / original) * 100
                
            return f"{percentage:.1f}%"
        except (ValueError, TypeError, ZeroDivisionError):
            return 'auto_calculated'

    # ===================================================================
    # MAIN RELAXATION METHODS (Current implementation)
    # ===================================================================

    def _apply_iterative_complex_relaxation(self, user_input):
        """
        Applies iterative complex relaxation, simultaneously weakening ALL parameters
        until reaching the minimum threshold of listings.
        
        Args:
            user_input: Original user criteria
            
        Returns:
            Tuple: (filtered_dataframe, relaxed_user_input, summary)
        """
        print("🔄 Starting iterative complex relaxation...")
        
        # Use flexible relaxation parameters
        step_percent = self.relaxation_step  # Default 5%
        max_relaxation_percent = self.max_relaxation  # Default 500% or smart calculated
        max_iterations = max_relaxation_percent // step_percent  # Calculate iterations from max_relaxation
        
        print(f"  📊 Using parameters: step={step_percent}%, max_relaxation={max_relaxation_percent}%, max_iterations={max_iterations}")
        
        current_input = [item.copy() for item in user_input]
        original_values = {item['parameter']: item['value'] for item in user_input}
        
        iteration = 0
        current_count = len(self._filter_dataframe(current_input))
        
        print(f"  Initial count: {current_count} listings")
        print(f"  Target: {self.target_threshold} listings")
        
        while current_count < self.target_threshold and iteration < max_iterations:
            iteration += 1
            relaxation_percent = iteration * step_percent
            
            # Stop if we exceed max_relaxation
            if relaxation_percent > max_relaxation_percent:
                print(f"  ⚠️ Reached max relaxation limit ({max_relaxation_percent}%)")
                break
            
            # Apply relaxation to ALL parameters simultaneously
            for item in current_input:
                parameter = item['parameter']
                original_value = original_values[parameter]
                operator = item['operator']
                
                if operator in ['<=', '<']:
                    # Increase maximum (weaken upper constraint)
                    item['value'] = original_value * (1 + relaxation_percent / 100)
                    
                elif operator in ['>=', '>']:
                    # Decrease minimum (weaken lower constraint)
                    new_value = original_value * (1 - relaxation_percent / 100)
                    item['value'] = max(0, new_value)  # Don't allow negative values
                    
                elif operator == '==':
                    # Create range around exact value
                    range_expansion = original_value * (relaxation_percent / 100)
                    item['value'] = {
                        'min': max(0, original_value - range_expansion),
                        'max': original_value + range_expansion,
                        'original': original_value
                    }
            
            # Check result after relaxation
            current_count = len(self._filter_dataframe(current_input))
            
            print(f"  Iteration {iteration}: {relaxation_percent}% relaxation → {current_count} listings")
            
            # If target reached, break
            if current_count >= self.target_threshold:
                print(f"✅ Target reached at iteration {iteration}!")
                break
        
        # Form result
        if current_count >= self.target_threshold:
            summary = self._generate_complex_relaxation_summary(original_values, current_input, relaxation_percent)
            relaxed_df = self._filter_dataframe(current_input)
            return relaxed_df, current_input, summary
        else:
            # If unable to reach target, apply maximum relaxation
            print(f"⚠️ Unable to reach {self.target_threshold} listings even with {relaxation_percent}% relaxation")
            summary = f"Maximum relaxation applied ({relaxation_percent}%) but only {current_count} listings found. Consider loosening your criteria further."
            relaxed_df = self._filter_dataframe(current_input)
            return relaxed_df, current_input, summary

    def _generate_complex_relaxation_summary(self, original_values, relaxed_input, relaxation_percent):
        """Generates description of complex relaxation"""
        changes = []
        
        for item in relaxed_input:
            parameter = item['parameter']
            original_value = original_values[parameter]
            new_value = item['value']
            operator = item['operator']
            
            if isinstance(new_value, dict):
                changes.append(f"parameter '{parameter}' (originally '{original_value}') was expanded to range {new_value['min']:.1f}-{new_value['max']:.1f}")
            elif operator in ['<=', '<']:
                changes.append(f"parameter '{parameter}' (originally '{original_value}') was increased to '{new_value:.1f}'")
            elif operator in ['>=', '>']:
                changes.append(f"parameter '{parameter}' (originally '{original_value}') was decreased to '{new_value:.1f}'")
        
        changes_string = ", ".join(changes)
        return f"Complex relaxation applied ({relaxation_percent}%): {changes_string} to provide sufficient results based on available data."

    def get_relaxed_search(self, user_input):
        """
        Main relaxation method with flexible parameters. 
        Uses iterative complex relaxation respecting self.max_relaxation limit.
        """
        initial_df = self._filter_dataframe(user_input)
        initial_count = len(initial_df)
        
        print(f"🔍 Initial check: {initial_count} listings found")
        
        if initial_count >= self.target_threshold:
            print(f"✅ Sufficient results ({initial_count} >= {self.target_threshold}), no relaxation needed")
            summary = "Your search query did not require changes and was executed as is."
            return initial_df, user_input, summary
        
        print(f"⚠️ Insufficient results ({initial_count} < {self.target_threshold})")
        return self._apply_iterative_complex_relaxation(user_input)

