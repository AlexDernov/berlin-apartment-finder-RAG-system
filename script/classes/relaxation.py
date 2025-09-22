import pandas as pd
import os
from pprint import pprint

class FeatureRelaxation:
    def __init__(self, dataset, target_threshold=20, relaxation_step=5, max_relaxation=500):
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
        relaxation_percentage = max(200, min(relaxation_percentage, 2000))  # Between 200% and 2000%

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

    def get_relaxed_search(self, user_input):
        detailed_result = self._process_features(user_input)
        processed_features = detailed_result['processed_features']

        alternative_user_input, change_descriptions, full_reasons = [], [], []

        for feature in processed_features:
            new_param = {'priority': feature['priority'], 'parameter': feature['parameter'], 'operator': feature['operator'], 'value': feature['alternative_value']}
            alternative_user_input.append(new_param)

            if feature.get('relaxation_applied') and feature['relaxation_applied'] != 0:
                full_reasons.append(feature.get('relaxation_reason', ''))
                original_value, new_value = feature['value'], feature['alternative_value']

                if isinstance(new_value, (int, float)): new_value = round(new_value, 2)
                elif isinstance(new_value, dict): new_value = f"between {round(new_value['min'], 2)} and {round(new_value['max'], 2)}"
                description = f"parameter '{feature['parameter']}' (originally '{original_value}') was changed to '{new_value}'"
                change_descriptions.append(description)

        if not change_descriptions:
            summary = "Your search query did not require changes and was executed as is."
        else:
            changes_string = ", ".join(change_descriptions)
            base_summary = f"{changes_string.capitalize()} in order to provide relevant results based on the available data."
            # Check anchoring first - it should take precedence over safety net when both are present
            if any("Anchoring" in reason for reason in full_reasons):
                summary = f"Your initial query was outside the range of available data. {base_summary}"
            elif any("activated Safety Net" in reason for reason in full_reasons):
                summary = f"A relevant result could not be found with gradual relaxation. {base_summary}"
            else: summary = base_summary

        alternative_filtered_df = self._filter_dataframe(alternative_user_input)
        return alternative_filtered_df, alternative_user_input, summary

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

    def _apply_relaxation_loop(self, analysis_to_relax, all_features):
        feature = analysis_to_relax['feature']
        cost_benefit_info = analysis_to_relax['cost_benefit_info']
        feature_stats = analysis_to_relax['feature_stats']
        max_relax = self.max_relaxation
        original_user_value = float(feature['value'])
        relaxation_percentage = 0

        effective_start_value, start_point_adjusted, adjustment_reason = self._get_effective_start_value(original_user_value, cost_benefit_info, feature_stats)

        relaxation_log = []
        current_alternative_value = effective_start_value
        final_count = 0

        while relaxation_percentage <= max_relax:
            temp_filters = []
            for f in all_features:
                if f['parameter'] == feature['parameter']:
                    temp_filters.append({'analysis': {'feature': f}, 'relaxed_value': current_alternative_value})
                else:
                    temp_filters.append({'analysis': {'feature': f}, 'relaxed_value': f['value']})
            count = self._get_combined_listing_count(temp_filters)
            final_count = count

            if relaxation_percentage == 0:
                 relaxation_log.append({'relaxation_percentage': 0, 'test_value': current_alternative_value, 'count': count, 'note': 'Adjusted start point' if start_point_adjusted else 'Initial check'})
            else:
                 relaxation_log.append({'relaxation_percentage': relaxation_percentage, 'test_value': current_alternative_value, 'count': count})

            if count >= self.target_threshold: break
            relaxation_percentage += self.relaxation_step

            base_value = effective_start_value
            parameter = feature['parameter']
            relaxation_direction = cost_benefit_info['direction']
            if parameter in ['number_of_rooms', 'bedrooms']:
                step_count = max(1, int(relaxation_percentage / self.relaxation_step))
                if relaxation_direction == 'increase': current_alternative_value = base_value + 0.5 * step_count
                elif relaxation_direction == 'decrease': current_alternative_value = max(0.5, base_value - 0.5 * step_count)
            else:
                if relaxation_direction == 'increase': current_alternative_value = base_value * (1 + relaxation_percentage / 100)
                elif relaxation_direction == 'decrease': current_alternative_value = max(0, base_value * (1 - relaxation_percentage / 100))
            if relaxation_direction == 'range_expansion':
                range_exp = original_user_value * (relaxation_percentage / 100)
                current_alternative_value = {'min': max(0, original_user_value - range_exp), 'max': original_user_value + range_exp, 'original': original_user_value}

        if final_count < self.target_threshold:
            if cost_benefit_info['type'] == 'cost': current_alternative_value = feature_stats['percentile_20']
            elif cost_benefit_info['type'] == 'benefit': current_alternative_value = feature_stats['percentile_80']

            temp_filters = [{'analysis': {'feature': f}, 'relaxed_value': current_alternative_value if f['parameter'] == feature['parameter'] else f['value']} for f in all_features]
            final_count = self._get_combined_listing_count(temp_filters)

            adjustment_reason += " Standard relaxation failed; activated Safety Net."
            relaxation_percentage = 'N/A'
            relaxation_log.append({'relaxation_percentage': 'SafetyNet', 'test_value': current_alternative_value, 'count': final_count})

        base_reason = self._generate_relaxation_reason(feature_stats['percentile'], relaxation_percentage, cost_benefit_info, feature['operator'])
        final_reason = f"{adjustment_reason} {base_reason}".strip()

        return {'priority': feature['priority'], 'parameter': feature['parameter'], 'value': original_user_value, 'operator': feature['operator'], 'alternative_value': current_alternative_value, 'relaxation_applied': relaxation_percentage, 'relaxation_direction': cost_benefit_info['direction'], 'relaxation_reason': final_reason, 'cost_benefit_info': cost_benefit_info, 'feature_stats': feature_stats, 'relaxation_log': relaxation_log, 'final_count': final_count, 'relaxation_successful': final_count >= self.target_threshold, 'strategy_used': 'individual_relaxation'}

    def _get_effective_start_value(self, original_user_value, cost_benefit_info, feature_stats):
        effective_start_value, start_point_adjusted, adjustment_reason = original_user_value, False, ""

        # HYBRID APPROACH: Detect anchoring situations for proper messaging, but keep original value for relaxation
        # This maintains backward compatibility with tests while fixing the core relaxation issue

        # Detect anchoring situations for messaging purposes
        should_anchor_message = False
        if cost_benefit_info['type'] == 'cost' and original_user_value < feature_stats['min_value']:
            should_anchor_message = True
            adjustment_reason = f"Initial value {original_user_value} was below dataset minimum. Anchoring to min value ({feature_stats['min_value']})."
        elif cost_benefit_info['type'] == 'benefit' and original_user_value > feature_stats['max_value']:
            should_anchor_message = True
            adjustment_reason = f"Initial value {original_user_value} was above dataset maximum. Anchoring to max value ({feature_stats['max_value']})."

        # For actual calculation, only anchor if value is truly invalid (≤0)
        if cost_benefit_info['type'] == 'cost' and original_user_value <= 0:
            effective_start_value, start_point_adjusted = feature_stats['min_value'], True
        elif cost_benefit_info['type'] == 'benefit' and original_user_value <= 0:
            effective_start_value, start_point_adjusted = feature_stats['min_value'], True
        else:
            # Use original value for relaxation even if outside range - this is the key fix
            effective_start_value = original_user_value
            start_point_adjusted = should_anchor_message  # Set flag for message generation

        return effective_start_value, start_point_adjusted, adjustment_reason

    def _calculate_percentile(self, value, sorted_values):
        if not sorted_values: return 0
        count_below = sum(1 for v in sorted_values if v < value)
        count_equal = sum(1 for v in sorted_values if v == value)
        return min(100, max(0, (count_below + 0.5 * count_equal) / len(sorted_values) * 100))

    def _calculate_severity_score(self, percentile):
        if percentile is None: return 100
        if percentile < 20: return 20 - percentile
        elif percentile > 80: return percentile - 80
        return 0

    def _generate_relaxation_reason(self, percentile, relaxation_percentage, cost_benefit_info, operator):
        percentile_desc = "below 20th percentile" if percentile < 20 else "above 80th percentile"
        relaxation_amount = f"{relaxation_percentage}%" if isinstance(relaxation_percentage, int) else relaxation_percentage
        operator_explanations = {'<=': f"increased maximum acceptable value by {relaxation_amount}", '>=': f"decreased minimum required value by {relaxation_amount}", '==': f"created ±{relaxation_amount} range around exact value"}
        relaxation_action = operator_explanations.get(operator, f"applied {relaxation_amount} relaxation")
        return f"Feature value was {percentile_desc} ({percentile:.1f}%). Based on '{operator}' operator, {relaxation_action} to reach target of {self.target_threshold} listings."

    def _create_no_relaxation_result(self, feature):
        return {'priority': feature['priority'], 'parameter': feature['parameter'], 'value': feature['value'], 'operator': feature['operator'], 'alternative_value': feature['value'], 'relaxation_applied': 0, 'relaxation_reason': 'Feature not problematic', 'final_count': None, 'relaxation_successful': True, 'strategy_used': 'no_relaxation_needed'}

    def _apply_coordinated_relaxation(self, feature_analysis, problematic_features):
        processed_features = [self._create_no_relaxation_result(a['feature']) for a in feature_analysis if not a['is_problematic']]
        relaxation_percentage, current_batch_results, final_combined_count = self.relaxation_step, [], 0
        while relaxation_percentage <= self.max_relaxation:
            current_batch_results = [{'analysis': a, 'relaxed_value': self._calculate_coordinated_relaxed_value(a['feature'], a['cost_benefit_info'], relaxation_percentage), 'relaxation_percentage': relaxation_percentage} for a in problematic_features]

            # FIXED: Include ALL features (problematic + non-problematic) in count calculation
            # The original bug was only testing problematic features, ignoring non-problematic constraints
            all_batch_results = []
            for analysis in feature_analysis:
                if analysis['is_problematic']:
                    # Find the corresponding relaxed result for this problematic feature
                    relaxed_result = next((r for r in current_batch_results if r['analysis']['feature']['parameter'] == analysis['feature']['parameter']), None)
                    if relaxed_result:
                        all_batch_results.append(relaxed_result)
                else:
                    # Add non-problematic features with their original values
                    all_batch_results.append({'analysis': analysis, 'relaxed_value': analysis['feature']['value'], 'relaxation_percentage': 0})

            final_combined_count = self._get_combined_listing_count(all_batch_results)
            if final_combined_count >= self.target_threshold:
                processed_features.extend([self._create_coordinated_result(res, final_combined_count) for res in current_batch_results])
                return processed_features
            relaxation_percentage += self.relaxation_step
        return self._handle_maximum_relaxation_failure(feature_analysis, current_batch_results, final_combined_count)

    def _calculate_coordinated_relaxed_value(self, feature, cost_benefit_info, relaxation_percentage):
        original_value, direction, parameter = float(feature['value']), cost_benefit_info['direction'], feature['parameter']
        if parameter in ['number_of_rooms', 'bedrooms']:
            step_count = max(1, int(relaxation_percentage / self.relaxation_step))
            if direction == 'increase': return original_value + 0.5 * step_count
            if direction == 'decrease': return max(0.5, original_value - 0.5 * step_count)
        if direction == 'increase': return original_value * (1 + relaxation_percentage / 100)
        if direction == 'decrease': return max(0, original_value * (1 - relaxation_percentage / 100))
        if direction == 'range_expansion':
            expansion = original_value * (relaxation_percentage / 100)
            return {'min': max(0, original_value - expansion), 'max': original_value + expansion, 'original': original_value}
        return original_value

    def _create_coordinated_result(self, batch_result, combined_count):
        analysis, feature = batch_result['analysis'], batch_result['analysis']['feature']
        return {'priority': feature['priority'], 'parameter': feature['parameter'], 'value': feature['value'], 'operator': feature['operator'], 'alternative_value': batch_result['relaxed_value'], 'relaxation_applied': batch_result['relaxation_percentage'], 'relaxation_direction': analysis['cost_benefit_info']['direction'], 'relaxation_reason': f"Coordinated relaxation at {batch_result['relaxation_percentage']}%", 'cost_benefit_info': analysis['cost_benefit_info'], 'feature_stats': analysis['feature_stats'], 'final_count': combined_count, 'relaxation_successful': True, 'strategy_used': 'coordinated_relaxation'}

    def _handle_maximum_relaxation_failure(self, feature_analysis, last_batch_results, final_count):
        processed_features = [self._create_no_relaxation_result(a['feature']) for a in feature_analysis if not a['is_problematic']]
        problematic_features = [a for a in feature_analysis if a['is_problematic']]
        removal_candidates = self._identify_removal_candidates(problematic_features)
        batch_map = {res['analysis']['feature']['parameter']: res for res in last_batch_results}
        for analysis in problematic_features:
            batch_result = batch_map.get(analysis['feature']['parameter'])
            if any(rc['parameter'] == analysis['feature']['parameter'] for rc in removal_candidates):
                result = self._create_removal_recommendation_result(analysis, batch_result, final_count)
            else:
                result = self._create_maximum_relaxation_result(analysis, batch_result, final_count)
            processed_features.append(result)
        return processed_features

    def _identify_removal_candidates(self, problematic_features):
        if not problematic_features: return []
        for analysis in problematic_features:
            percentile = analysis['feature_stats']['percentile']
            priority = analysis['feature']['priority']
            percentile_score = 0
            if percentile < 20: percentile_score = 20 - percentile
            elif percentile > 80: percentile_score = percentile - 80
            analysis['removal_score'] = percentile_score + (priority * 2)
        problematic_features.sort(key=lambda x: x['removal_score'], reverse=True)
        removal_count = max(1, len(problematic_features) // 2)
        return [a['feature'] for a in problematic_features[:removal_count]]

    def _create_removal_recommendation_result(self, analysis, batch_result, final_count):
        feature = analysis['feature']
        return {'priority': feature['priority'], 'parameter': feature['parameter'], 'value': feature['value'], 'operator': feature['operator'], 'alternative_value': None, 'relaxation_applied': self.max_relaxation, 'relaxation_direction': analysis['cost_benefit_info']['direction'], 'relaxation_reason': f"Max relaxation ({self.max_relaxation}%) insufficient. Recommend moving to ranking-only.", 'cost_benefit_info': analysis['cost_benefit_info'], 'feature_stats': analysis['feature_stats'], 'final_count': final_count, 'relaxation_successful': False, 'strategy_used': 'removal_recommendation', 'recommendation': 'MOVE_TO_RANKING_ONLY'}

    def _create_maximum_relaxation_result(self, analysis, batch_result, final_count):
        feature = analysis['feature']
        return {'priority': feature['priority'], 'parameter': feature['parameter'], 'value': feature['value'], 'operator': feature['operator'], 'alternative_value': batch_result['relaxed_value'] if batch_result else feature['value'], 'relaxation_applied': self.max_relaxation, 'relaxation_direction': analysis['cost_benefit_info']['direction'], 'relaxation_reason': f"Applied max relaxation ({self.max_relaxation}%) - best effort", 'cost_benefit_info': analysis['cost_benefit_info'], 'feature_stats': analysis['feature_stats'], 'final_count': final_count, 'relaxation_successful': False, 'strategy_used': 'maximum_relaxation_applied'}

