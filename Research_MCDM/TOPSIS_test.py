import pandas as pd
import numpy as np

# ==============================================================================
# The TOPSISDistrictRecommender Class (Corrected Version)
# ==============================================================================
class TOPSISDistrictRecommender:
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
        # This list is now more robust to handle both friendly names and column names
        HARD_FILTER_PARAMS = ["price", "bedrooms", "price_euro", "number_of_rooms"] 

        for item in user_request:
            param_name = item.get("parameter")
            if not param_name: continue
            
            column_name = self._get_column_name(param_name)
            if column_name not in self.listings_df.columns:
                print(f"Warning: Parameter '{param_name}' (column '{column_name}') not found in DataFrame. Skipping.")
                continue

            value_key = f"{param_name}_value"
            value = item.get(value_key)

            is_hard_filter = False
            # Check if the user-facing parameter name is a designated filter
            if param_name in HARD_FILTER_PARAMS and value is not None and not pd.isna(value):
                is_hard_filter = True
                filter_type = "exact" if "rooms" in column_name else "max"
                hard_filters[column_name] = {"value": value, "type": filter_type}

            # Add to soft criteria if a priority is given (hybrid approach)
            if item.get("priority") is not None:
                soft_criteria.append({
                    "parameter": param_name,
                    "column": column_name,
                    "priority": item["priority"],
                    "type": self._determine_topsis_type(column_name)
                })
                
        return hard_filters, soft_criteria

    def _filter_listings(self, hard_filters: dict):
        if not hard_filters:
            return self.listings_df.copy()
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
        """Executes the TOPSIS algorithm on the aggregated data."""
        
        if data_for_topsis.shape[0] == 1:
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
            if (max_val - min_val) == 0:
                normalized_matrix[:, j] = 0.5; continue
            if criteria_types[j] == 'benefit':
                normalized_matrix[:, j] = (col - min_val) / (max_val - min_val)
            else:
                normalized_matrix[:, j] = (max_val - col) / (max_val - min_val)
        
        weighted_matrix = normalized_matrix * weights
        ideal_best = np.max(weighted_matrix, axis=0)
        ideal_worst = np.min(weighted_matrix, axis=0)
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

        primary_filter_col, primary_filter_val = next(
            ((col, conf['value']) for col, conf in hard_filters.items() if conf['type'] == 'exact'), (None, None)
        )
        
        reporting_cols = ['price_euro'] + soft_criteria_cols
        unique_reporting_cols = list(dict.fromkeys(reporting_cols))
        
        if primary_filter_col:
            avg_stats_df = self.listings_df[self.listings_df[primary_filter_col] == primary_filter_val].groupby("district_id")[unique_reporting_cols].mean().reset_index()
        else:
            avg_stats_df = self.listings_df.groupby("district_id")[unique_reporting_cols].mean().reset_index()

        final_report = pd.merge(results_df, avg_stats_df, on='district_id', how='left')
        final_report = final_report.sort_values(by='topsis_score', ascending=False).reset_index(drop=True)
        final_report['rank'] = final_report.index + 1
        
        final_report_cols = ['rank', 'district_id', 'topsis_score'] + unique_reporting_cols
        final_report = final_report[final_report_cols]
        final_report['topsis_score'] = final_report['topsis_score'] * 100

        filter_descs = [f"{col} ({conf['type']}: {conf['value']})" for col, conf in hard_filters.items()]
        explanation = f"""
        --- Explanation of Results ---
        This report is based on your filters: {', '.join(filter_descs) or 'None'}.
        - Districts matching these filters were ranked based on your preferences for: {', '.join([c['parameter'] for c in soft_criteria])}.
        - The 'topsis_score' shows the percentage match to your preferences (higher is better).
        - The other columns show the average market values for apartments in that district that match your primary filter (e.g., number of rooms).
        """
        
        return final_report.round(2), explanation.strip()
    

# ==============================================================================
# Test Suite Setup
# ==============================================================================
if __name__ == '__main__':
    # Using a more complete DataFrame for robust testing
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
    
    # --- Define different test cases ---
    test_cases = [
        {
            "description": "Standard Request (Price and Rooms filter, other soft criteria)",
            "request": [
                {"priority": 3, "parameter": "price_euro", "price_euro_value": 2000},
                {"priority": 3, "parameter": "number_of_rooms", "number_of_rooms_value": 2},
                {"priority": 1, "parameter": "number_of_parks", "number_of_parks_value": np.nan},
                {"priority": 2, "parameter": "distination_to_the_nearest_park", "distination_to_the_nearest_park_value": 0.3},
                {"priority": 2, "parameter": "distination_to_the_nearest_pool", "distination_to_the_nearest_pool_value": 1.0}
            ]
        },
        {
            "description": "Request with No Price Filter (all prices included)",
            "request": [
                {"priority": 3, "parameter": "number_of_rooms", "number_of_rooms_value": 2},
                {"priority": 2, "parameter": "price_euro"}, 
                {"priority": 1, "parameter": "number_of_parks"}
            ]
        },
        {
            "description": "Request with a New Parameter (Safety)",
            "request": [
                {"priority": 3, "parameter": "number_of_rooms", "number_of_rooms_value": 3},
                {"priority": 3, "parameter": "safety"}, # New parameter
                {"priority": 1, "parameter": "price_euro"}
            ]
        },
        {
            "description": "Request with Only Hard Filters (No Ranking because no priorities)",
            "request": [
                {"parameter": "price_euro", "price_euro_value": 3000},
                {"parameter": "number_of_rooms", "number_of_rooms_value": 4},
            ]
        },
        {
            "description": "Request with Only Soft Criteria (No Filtering)",
            "request": [
                {"priority": 3, "parameter": "price_euro"},
                {"priority": 2, "parameter": "safety"},
                {"priority": 1, "parameter": "distination_to_the_nearest_supermarket", "distination_to_the_nearest_supermarket_value": 0.5},
            ]
        },
        {
            "description": "Edge Case: Request with No Results",
            "request": [
                {"parameter": "price_euro", "price_euro_value": 1000},
                {"parameter": "number_of_rooms", "number_of_rooms_value": 5},
            ]
        }
    ]

    # --- Run the test suite ---
    recommender = TOPSISDistrictRecommender(full_ll_data)

    for i, test in enumerate(test_cases):
        print("="*80)
        print(f"RUNNING TEST {i+1}: {test['description']}")
        print("="*80)
        
        try:
            final_report, explanation = recommender.recommend(test['request'])
            
            if final_report is not None:
                print("\n--- Final District Rankings ---")
                print(final_report)
                print(explanation)
            else:
                print(explanation)
        except Exception as e:
            print(f"\n!!!!!! An error occurred during this test: {e} !!!!!!")
        
        print("\n\n")
