import pandas as pd
import numpy as np

# ==============================================================================
# The DistrictRecommender Class (Copy of the latest correct version)
# ==============================================================================
class DistrictRecommender:
    """
    A class to recommend districts based on user preferences.
    It dynamically handles any column from the dataset, separating user criteria
    into hard filters and soft preferences for TOPSIS ranking.
    """
    def __init__(self, listings_df: pd.DataFrame):
        if not isinstance(listings_df, pd.DataFrame):
            raise TypeError("listings_df must be a pandas DataFrame.")
        self.listings_df = listings_df
        self.column_map = {
            "price": "price_euro", 
            "bedrooms": "number_of_rooms",
            "parks": "number_of_parks"
        }

    def _get_column_name(self, param_name: str) -> str:
        return self.column_map.get(param_name, param_name)

    def _determine_topsis_type(self, column_name: str) -> str:
        cost_keywords = ['price', 'distance', 'distination', 'cost']
        if any(keyword in column_name.lower() for keyword in cost_keywords):
            return 'cost'
        return 'benefit'

    def _parse_request(self, user_request: list):
        hard_filters = {}
        soft_criteria = []
        HARD_FILTER_PARAMS = ["price", "bedrooms", "price_euro", "number_of_rooms"]

        for item in user_request:
            param_name = item.get("parameter")
            if not param_name: continue
            
            column_name = self._get_column_name(param_name)
            if column_name not in self.listings_df.columns:
                continue

            value_key = f"{param_name}_value"
            value = item.get(value_key)

            is_hard_filter = False
            if param_name in HARD_FILTER_PARAMS and value is not None and not pd.isna(value):
                is_hard_filter = True
                filter_type = "exact" if "rooms" in column_name else "max"
                hard_filters[column_name] = {"value": value, "type": filter_type}

            if item.get("priority") is not None:
                soft_criteria.append({
                    "parameter": param_name,
                    "column": column_name,
                    "priority": item["priority"],
                    "type": self._determine_topsis_type(column_name)
                })
                
        return hard_filters, soft_criteria

    def _filter_listings(self, hard_filters: dict):
        if not hard_filters: return self.listings_df.copy()
        query_conditions = []
        query_params = {}
        for i, (col, config) in enumerate(hard_filters.items()):
            param_key = f"val_{i}"
            query_params[param_key] = config['value']
            operator = "==" if config['type'] == "exact" else "<="
            query_conditions.append(f"`{col}` {operator} @{param_key}")
        query_string = " and ".join(query_conditions)
        return self.listings_df.query(query_string, local_dict=query_params).copy()

    def _run_topsis(self, data_for_topsis: pd.DataFrame, soft_criteria: list):
        if data_for_topsis.shape[0] <= 1:
            return pd.DataFrame({'district_id': data_for_topsis.index, 'topsis_score': [1.0]})

        criteria_columns = [c['column'] for c in soft_criteria]
        decision_matrix = data_for_topsis[criteria_columns].values
        
        priorities = np.array([c['priority'] for c in soft_criteria])
        weights = priorities / np.sum(priorities)
        criteria_types = [c['type'] for c in soft_criteria]

        normalized_matrix = np.zeros_like(decision_matrix, dtype=float)
        for j in range(decision_matrix.shape[1]):
            col = decision_matrix[:, j]
            min_val, max_val = np.min(col), np.max(col)
            if (max_val - min_val) == 0: normalized_matrix[:, j] = 0.5; continue
            if criteria_types[j] == 'benefit': normalized_matrix[:, j] = (col - min_val) / (max_val - min_val)
            else: normalized_matrix[:, j] = (max_val - col) / (max_val - min_val)
        
        weighted_matrix = normalized_matrix * weights
        ideal_best, ideal_worst = np.max(weighted_matrix, axis=0), np.min(weighted_matrix, axis=0)
        distances_best = np.sqrt(np.sum((weighted_matrix - ideal_best)**2, axis=1))
        distances_worst = np.sqrt(np.sum((weighted_matrix - ideal_worst)**2, axis=1))
        
        with np.errstate(divide='ignore', invalid='ignore'):
            relative_closeness = np.nan_to_num(distances_worst / (distances_best + distances_worst))

        return pd.DataFrame({'district_id': data_for_topsis.index, 'topsis_score': relative_closeness})

    def recommend(self, user_request: list):
        hard_filters, soft_criteria = self._parse_request(user_request)
        filtered_listings = self._filter_listings(hard_filters)

        if filtered_listings.empty:
            return None, "No apartments found that match your primary criteria."

        soft_criteria_cols = [c['column'] for c in soft_criteria]
        if not soft_criteria_cols:
            final_report = filtered_listings[['district_id']].drop_duplicates().reset_index(drop=True)
            return final_report, "Here are the districts that match your filters. No ranking was applied as no preferences were given."

        district_data_for_topsis = filtered_listings.groupby("district_id")[soft_criteria_cols].mean()
        results_df = self._run_topsis(district_data_for_topsis, soft_criteria)

        # Simplified reporting for clarity in validation
        results_df['topsis_score'] = results_df['topsis_score'] * 100
        results_df = results_df.sort_values(by='topsis_score', ascending=False).reset_index(drop=True)
        results_df['rank'] = results_df.index + 1
        
        return results_df[['rank', 'district_id', 'topsis_score']].round(2), "OK"

# ==============================================================================
# Independent Validation Logic (CORRECTED)
# ==============================================================================
def calculate_expected_result(listings_df: pd.DataFrame, user_request: list):
    """
    A standalone, simple implementation of the recommendation logic to serve as a 'golden standard' for validation.
    """
    # 1. Parse request (simplified version)
    hard_filters = {}
    soft_criteria = []
    HARD_FILTER_PARAMS = ["price", "bedrooms", "price_euro", "number_of_rooms"]
    column_map = {"price": "price_euro", "bedrooms": "number_of_rooms", "parks": "number_of_parks"}

    for item in user_request:
        param_name = item.get("parameter")
        if not param_name: continue
        column_name = column_map.get(param_name, param_name)
        if column_name not in listings_df.columns: continue
        value_key = f"{param_name}_value"
        value = item.get(value_key)

        is_hard_filter = False
        if param_name in HARD_FILTER_PARAMS and value is not None and not pd.isna(value):
            is_hard_filter = True
            filter_type = "exact" if "rooms" in column_name else "max"
            hard_filters[column_name] = {"value": value, "type": filter_type}
        
        if item.get("priority") is not None:
            cost_keywords = ['price', 'distance', 'distination', 'cost']
            topsis_type = 'cost' if any(k in column_name.lower() for k in cost_keywords) else 'benefit'
            soft_criteria.append({"column": column_name, "priority": item["priority"], "type": topsis_type})

    # 2. Filter listings
    filtered_df = listings_df.copy()
    for col, config in hard_filters.items():
        if config['type'] == 'exact':
            filtered_df = filtered_df[filtered_df[col] == config['value']]
        else:
            filtered_df = filtered_df[filtered_df[col] <= config['value']]
    
    if filtered_df.empty: return None, "No apartments found that match your primary criteria."

    soft_criteria_cols = [c['column'] for c in soft_criteria]
    if not soft_criteria_cols:
        return filtered_df[['district_id']].drop_duplicates().reset_index(drop=True), "Filtered only"
    
    # 3. Aggregate and Run TOPSIS
    agg_df = filtered_df.groupby('district_id')[soft_criteria_cols].mean()
    if agg_df.shape[0] <= 1:
        result = pd.DataFrame({'district_id': agg_df.index, 'topsis_score': [100.0]})
    else:
        # Manual TOPSIS calculation
        matrix = agg_df.values
        priorities = np.array([c['priority'] for c in soft_criteria])
        weights = priorities / np.sum(priorities)
        types = [c['type'] for c in soft_criteria]
        
        norm_matrix = np.zeros_like(matrix, dtype=float)
        for j in range(matrix.shape[1]):
            col = matrix[:, j]
            min_v, max_v = np.min(col), np.max(col)
            if (max_v - min_v) == 0: norm_matrix[:, j] = 0.5; continue
            if types[j] == 'benefit': 
                norm_matrix[:, j] = (col - min_v) / (max_v - min_v)
            else: 
                # *** BUG FIX WAS HERE: Corrected the normalization formula for cost criteria ***
                norm_matrix[:, j] = (max_v - col) / (max_v - min_v)
        
        weighted = norm_matrix * weights
        best, worst = np.max(weighted, axis=0), np.min(weighted, axis=0)
        dist_best = np.sqrt(np.sum((weighted - best)**2, axis=1))
        dist_worst = np.sqrt(np.sum((weighted - worst)**2, axis=1))
        
        with np.errstate(divide='ignore', invalid='ignore'):
            score = np.nan_to_num(dist_worst / (dist_best + dist_worst)) * 100
        result = pd.DataFrame({'district_id': agg_df.index, 'topsis_score': score})

    result = result.sort_values(by='topsis_score', ascending=False).reset_index(drop=True)
    result['rank'] = result.index + 1
    return result[['rank', 'district_id', 'topsis_score']].round(2), "OK"


def validate_results(test_description, actual_report, expected_report):
    """Compares two dataframes to validate the test results."""
    print(f"--- VALIDATING: {test_description} ---")
    errors = []
    
    if actual_report is None and expected_report is None:
        print("[PASS] Both actual and expected results are None, as expected.")
        return True
    if actual_report is None or expected_report is None:
        errors.append(f"Mismatch in results existence. Actual: {type(actual_report)}, Expected: {type(expected_report)}")
    else:
        if len(actual_report) != len(expected_report):
            errors.append(f"Expected {len(expected_report)} rows, but got {len(actual_report)}.")
        
        # *** BUG FIX FOR KEYERROR: Check for score column before comparing ***
        if 'topsis_score' in actual_report.columns and 'topsis_score' in expected_report.columns:
            if not actual_report['district_id'].equals(expected_report['district_id']):
                 errors.append(f"District ranking order mismatch. Expected {expected_report['district_id'].tolist()}, got {actual_report['district_id'].tolist()}.")
            if not np.allclose(actual_report['topsis_score'], expected_report['topsis_score'], atol=0.1):
                errors.append(f"TOPSIS scores mismatch. Expected {expected_report['topsis_score'].tolist()}, got {actual_report['topsis_score'].tolist()}.")
        elif 'district_id' in actual_report.columns and 'district_id' in expected_report.columns:
             # For cases with no ranking, just check if the districts match (order doesn't matter)
             if set(actual_report['district_id']) != set(expected_report['district_id']):
                 errors.append(f"District ID mismatch. Expected {set(expected_report['district_id'])}, got {set(actual_report['district_id'])}")
        else:
            errors.append("One of the reports is missing the 'district_id' column.")


    if not errors:
        print("[PASS] All checks passed.")
        return True
    else:
        print(f"[FAIL] {len(errors)} check(s) failed:")
        for error in errors: print(f"  - {error}")
        return False

# ==============================================================================
# Test Suite Setup (UPDATED WITH FULL DATASET)
# ==============================================================================
if __name__ == '__main__':
    # Using the complete DataFrame as requested
    full_ll_data = pd.DataFrame({
        "listing_id": ["WG_1199_20_10625", "WOH_2772_178_14055", "STU_495_43_13627","MAI_8000_187_10789", "HAU_5500_200_14195", "MOA_746_276_87990","CHA_675_8346_78556", "STU_1800_100_11008"],
        "district_id": ["11004004", "11004004", "11002002", "11002002", "11005005", "11006006", "11007007", "11008008"],
        "number_of_rooms": [2, 2, 1, 3, 2, 4, 1, 2],
        "price_euro": [2500, 1800, 1500, 2000, 2200, 3000, 1600, 1900],
        "number_of_parks": [3, 3, 5, 5, 7, 8, 9, 10],
        "number_of_schools": [8, 8, 10, 10, 15, 17, 18, 19],
        "number_of_kindergartens": [10, 10, 12, 12, 18, 20, 21, 22],
        "number_of_universities": [1, 1, 0, 0, 0, 0, 0, 1],
        "number_of_pools": [2, 2, 0, 0, 2, 1, 2, 1],
        "number_of_ubahn_lines": [5, 5, 4, 4, 6, 8, 7, 9],
        "number_of_bus_tram_stops": [15, 15, 8, 8, 20, 25, 18, 22],
        "distination_to_city_center": [1, 2, 5, 7, 6, 15, 35, 40],
        "distination_to_the_nearest_park": [0.1, 0.5, 1.5, 2, 0.3, 2, 0.9, 1.2],
        "distination_to_the_nearest_pool": [1, 1.5, 4, 5, 3, 5, 7, 3],
        "distination_to_the_nearest_kindergarten": [0.5, 2, 3, 2, 0.5, 0.9, 0.5, 0.3],
        "distination_to_the_nearest_school": [2, 1, 0.5, 0.2, 0.9, 1.3, 1.8, 2],
        "distination_to_the_nearest_university": [2.4, 1.5, 4, 5, 8, 15, 20, 1.8],
        "distination_to_the_nearest_ubahn": [0.3, 0.5, 1, 2, 0.7, 3, 4, 5],
        "distination_to_the_nearest_bus_tram_stop": [0.1, 0.3, 0.5, 0.7, 0.2, 1, 1.5, 2],
        "number_of_banks": [5, 5, 3, 3, 8, 10, 12, 15],
        "number_of_hospitals": [1, 1, 2, 2, 2, 2, 3, 3],
        "number_of_supermarkets": [4, 4, 2, 2, 7, 9, 10, 12],
        "distination_to_the_nearest_bank": [0.2, 0.5, 1, 1.2, 0.3, 0.8, 1.5, 2],
        "distination_to_the_nearest_hospital": [0.5, 1, 2, 2.5, 1, 1.5, 3, 3.2],
        "distination_to_the_nearest_supermarket": [0.3, 0.6, 1.5, 2, 0.5, 0.9, 1.8, 2.2],
        "safety": [8.5, 8.5, 7.5, 7.5, 7.8, 6.0, 5.5, 7.0]
    })
    
    test_cases = [
        {"description": "Standard Request","request": [{"priority": 3, "parameter": "price", "price_value": 2000}, {"priority": 3, "parameter": "bedrooms", "bedrooms_value": 2},{"priority": 1, "parameter": "parks"}]},
        {"description": "Request with No Price Filter","request": [{"priority": 3, "parameter": "bedrooms", "bedrooms_value": 2},{"priority": 2, "parameter": "price"}, {"priority": 1, "parameter": "parks"}]},
        {"description": "Request with a New Parameter (Safety)","request": [{"priority": 3, "parameter": "bedrooms", "bedrooms_value": 3},{"priority": 3, "parameter": "safety"},{"priority": 1, "parameter": "price"}]},
        {"description": "Request with Only Hard Filters","request": [{"parameter": "price", "price_value": 3000},{"parameter": "bedrooms", "bedrooms_value": 4}]},
        {"description": "Edge Case: No Results","request": [{"parameter": "price", "price_value": 1000},{"parameter": "bedrooms", "bedrooms_value": 5}]}
    ]

    recommender = DistrictRecommender(full_ll_data)
    all_tests_passed = True

    for test in test_cases:
        print("="*50)
        actual_report, _ = recommender.recommend(test['request'])
        expected_report, _ = calculate_expected_result(full_ll_data, test['request'])
        
        if not validate_results(test['description'], actual_report, expected_report):
            all_tests_passed = False
    
    print("="*50)
    if all_tests_passed:
        print("\nCONCLUSION: ALL TESTS PASSED SUCCESSFULLY!")
    else:
        print("\nCONCLUSION: SOME TESTS FAILED.")

