import pandas as pd
from typing import Dict, List, Any, Tuple, Optional
from dataclasses import dataclass
import warnings
from input_parser import InputParser, ParsedInput

warnings.filterwarnings('ignore')


@dataclass
class PipelineResult:
    """Container for all pipeline results"""
    # Final results
    topsis_ranking: pd.DataFrame
    topsis_ranking_relaxed: Optional[pd.DataFrame]

    # Intermediate results
    parsed_input: Any  # ParsedInput object
    filtered_df: pd.DataFrame
    aggregated_df: pd.DataFrame

    # Relaxation results (if applicable)
    used_relaxation: bool
    relaxed_filtered_df: Optional[pd.DataFrame]
    relaxed_aggregated_df: Optional[pd.DataFrame]
    relaxed_user_input: Optional[List[Dict[str, Any]]]
    relaxation_summary: Optional[str]

    # Metadata
    original_listing_count: int
    filtered_listing_count: int
    district_count: int
    filter_status: str

    # def summary(self) -> str:
    #     """Generate summary of pipeline execution"""
    #     summary_lines = [
    #         "=" * 50,
    #         "PIPELINE EXECUTION SUMMARY",
    #         "=" * 50,
    #         f"Original listings: {self.original_listing_count}",
    #         f"Filtered listings: {self.filtered_listing_count}",
    #         f"Districts in result: {self.district_count}",
    #         f"Filter status: {self.filter_status}",
    #         f"Relaxation used: {'Yes' if self.used_relaxation else 'No'}",
    #     ]

    #     if self.used_relaxation and self.relaxation_summary:
    #         summary_lines.append(f"Relaxation summary: {self.relaxation_summary}")

    #     summary_lines.extend([
    #         "",
    #         "OUTPUT DATAFRAMES:",
    #         f"- TOPSIS ranking: {self.topsis_ranking.shape if self.topsis_ranking is not None else 'None'}",
    #         f"- TOPSIS ranking (relaxed): {self.topsis_ranking_relaxed.shape if self.topsis_ranking_relaxed is not None else 'None'}",
    #         f"- Aggregated districts: {self.aggregated_df.shape}",
    #         "=" * 50
    #     ])

    #     return "\n".join(summary_lines)
    def summary(self) -> str:
     """Generate summary of pipeline execution"""
     summary_lines = [
        "=" * 50,
        "PIPELINE EXECUTION SUMMARY",
        "=" * 50,
        f"Original listings: {self.original_listing_count}",
        f"Filtered listings: {self.filtered_listing_count}",
        f"Districts in result: {self.district_count}",
        f"Filter status: {self.filter_status}",
        f"Relaxation used: {'Yes' if self.used_relaxation else 'No'}",
     ]
    
     if self.used_relaxation and self.relaxation_summary:
        summary_lines.append(f"Relaxation summary: {self.relaxation_summary}")
    
     summary_lines.extend([
        "",
        "OUTPUT DATAFRAMES:",
        f"- TOPSIS ranking: {self.topsis_ranking.shape if self.topsis_ranking is not None else 'None'}",
        f"- TOPSIS ranking (relaxed): {self.topsis_ranking_relaxed.shape if self.topsis_ranking_relaxed is not None else 'None'}",
        f"- Aggregated districts: {self.aggregated_df.shape}",
     ])
    
     # Add TOPSIS ranking details
     if self.topsis_ranking is not None and len(self.topsis_ranking) > 0:
        summary_lines.extend([
            "",
            "DISTRICT RANKINGS (Original):",
            "-" * 30
        ])
        
        top_districts = self.topsis_ranking.head(10)
        for _, row in top_districts.iterrows():
            rank = int(row['rank'])
            district_id = int(row['district_id'])  # Use actual column name
            score = row['topsis_score']
            summary_lines.append(f"{rank:>3} {district_id:>10} {score:>8.2f}")
    
     # Add relaxed TOPSIS ranking if available
     if self.topsis_ranking_relaxed is not None and len(self.topsis_ranking_relaxed) > 0:
        summary_lines.extend([
            "",
            "DISTRICT RANKINGS (Relaxed):",
            "-" * 30
        ])
        
        top_districts_relaxed = self.topsis_ranking_relaxed.head(10)
        for _, row in top_districts_relaxed.iterrows():
            rank = int(row['rank'])
            district_id = int(row['district_id'])  # Use actual column name
            score = row['topsis_score']
            summary_lines.append(f"{rank:>3} {district_id:>10} {score:>8.2f}")
    
     summary_lines.append("=" * 50)
     return "\n".join(summary_lines)

class DistrictRankingPipeline:
    """
    Main pipeline for district ranking system

    Orchestrates:
    1. Input parsing
    2. Listing filtering
    3. Feature relaxation (if needed)
    4. District aggregation
    5. TOPSIS ranking
    """

    def __init__(self,
                 listings_csv: str = "data_droped_streets.csv",
                 districts_csv: str = "district_level_aggregated_data (3).csv",
                 min_listings_threshold: int = 20,
                 verbose: bool = True):
        """
        Initialize pipeline with data sources and configuration

        Args:
            listings_csv: Path to listings data
            districts_csv: Path to district features data
            min_listings_threshold: Minimum listings required before relaxation
            verbose: Whether to print detailed progress
        """
        self.listings_csv = listings_csv
        self.districts_csv = districts_csv
        self.min_listings_threshold = min_listings_threshold
        self.verbose = verbose

        # Load data
        self._load_data()

        # Initialize components (will be created as needed)
        self.input_parser = None
        self.filter_executor = None
        self.district_aggregator = None
        self.feature_relaxer = None
        self.topsis_ranker = None

    def _load_data(self):
        """Load CSV files"""
        if self.verbose:
            print(f"Loading data from CSV files...")

        try:
            self.listings_df = pd.read_csv(self.listings_csv)
            self.districts_df = pd.read_csv(self.districts_csv)

            if self.verbose:
                print(f"  Listings loaded: {len(self.listings_df)} rows, {len(self.listings_df.columns)} columns")
                print(f"  Districts loaded: {len(self.districts_df)} rows, {len(self.districts_df.columns)} columns")
        except Exception as e:
            raise ValueError(f"Error loading data: {e}")

    def run(self, user_input: List[Dict[str, Any]]) -> PipelineResult:
        """
        Execute the complete pipeline

        Args:
            user_input: List of user filter/preference dictionaries

        Returns:
            PipelineResult containing all outputs and intermediate results
        """
        if self.verbose:
            print("\n" + "=" * 50)
            print("STARTING DISTRICT RANKING PIPELINE")
            print("=" * 50)

        # Step 1: Parse user input
        parsed_input = self._parse_input(user_input)
        
        print("\n" + "=" * 50)
        # Step 2: Apply filters
        filtered_df, filter_status, applied_filters = self._apply_filters(
            parsed_input.listing_filters
        )
        
        print("\n" + "=" * 50)
        # Step 3: Check if relaxation is needed
        
        needs_relaxation = len(filtered_df) < self.min_listings_threshold
        
        if self.verbose:
           print(f"\n🔍 Relaxation check:")
           print(f"  Filtered listings: {len(filtered_df)}")
           print(f"  Minimum threshold: {self.min_listings_threshold}")
           print(f"  Needs relaxation: {needs_relaxation}")

        # Initialize relaxation variables
        relaxed_filtered_df = None
        relaxed_user_input = None
        relaxation_summary = None
        relaxed_aggregated_df = None
        topsis_ranking_relaxed = None
        
        print("\n" + "=" * 50)
        # Step 4: Apply relaxation if needed (uses ORIGINAL user_input)
        if needs_relaxation:
            if self.verbose:
                print(f"\n⚠️ Only {len(filtered_df)} listings found - applying feature relaxation...")
            
            # Relaxation should use the parsed and structured filters
            relaxed_filtered_df, relaxed_user_input, relaxation_summary = self._apply_relaxation(parsed_input.listing_filters)  

            if self.verbose and relaxed_filtered_df is not None:
                print(f"  Relaxation increased listings from {len(filtered_df)} to {len(relaxed_filtered_df)}")
        
        print("\n" + "=" * 50)
        # Step 5: Aggregate to district level
        aggregated_df = self._aggregate_districts(
            filtered_df,
            parsed_input.listing_filters,
            parsed_input.district_parameters
        )

        # Also aggregate relaxed results if available
        if relaxed_filtered_df is not None and len(relaxed_filtered_df) > 0:
            relaxed_aggregated_df = self._aggregate_districts(
                relaxed_filtered_df,
                parsed_input.listing_filters,  # Use original filters for consistency
                parsed_input.district_parameters
            )

        print("\n" + "=" * 50)
        # Step 6: Apply TOPSIS ranking on aggregated data
        topsis_ranking = self._apply_topsis(aggregated_df, user_input)

        # Also rank relaxed results if available
        if relaxed_aggregated_df is not None and len(relaxed_aggregated_df) > 0:
            topsis_ranking_relaxed = self._apply_topsis(relaxed_aggregated_df, relaxed_user_input)
        
        print("\n" + "=" * 50)
        # Step 7: Create result object
        result = PipelineResult(
            # Final results
            topsis_ranking=topsis_ranking,
            topsis_ranking_relaxed=topsis_ranking_relaxed,

            # Intermediate results
            parsed_input=parsed_input,
            filtered_df=filtered_df,
            aggregated_df=aggregated_df,

            # Relaxation results
            used_relaxation=needs_relaxation,
            relaxed_filtered_df=relaxed_filtered_df,
            relaxed_aggregated_df=relaxed_aggregated_df,
            relaxed_user_input=relaxed_user_input,
            relaxation_summary=relaxation_summary,

            # Metadata
            original_listing_count=len(self.listings_df),
            filtered_listing_count=len(filtered_df),
            district_count=len(aggregated_df) if aggregated_df is not None else 0,
            filter_status=filter_status
        )

        if self.verbose:
            print(result.summary())

        return result

    def _parse_input(self, user_input: List[Dict[str, Any]]) -> ParsedInput:
        """Parse user input using InputParser"""
        if self.verbose:
            print("STEP 1: PARSING USER INPUT")


        self.input_parser = InputParser(self.listings_df, self.districts_df)
        parsed_input = self.input_parser.parse_user_inputs(user_input)

        return parsed_input

    def _apply_filters(self, listing_filters: List[Dict[str, Any]]) -> Tuple[pd.DataFrame, str, List[str]]:
        """Apply filters using FilterExecutor"""
        if self.verbose:
            print("STEP 2: APPLYING LISTING FILTERS")

        # Import here to avoid circular dependency
        from filter_executor import FilterExecutor
        self.filter_executor = FilterExecutor(min_threshold=self.min_listings_threshold)
        result = self.filter_executor.apply_filters(
            self.listings_df,
            listing_filters,
            verbose=self.verbose
        )

        return result.filtered_df, result.status.value, result.applied_filters

    def _apply_relaxation(self, user_input: List[Dict[str, Any]]) -> Tuple[Optional[pd.DataFrame],
    Optional[List[Dict[str, Any]]],
    Optional[str]]:
        """Apply feature relaxation using original unfiltered dataset"""
        if self.verbose:
            print(f" Applying relaxation with {len(user_input)} user inputs")
        
        try:
            # Import here to avoid circular dependency
            from relaxation import FeatureRelaxation

            # FeatureRelaxation uses the ORIGINAL UNFILTERED dataset
            self.feature_relaxer = FeatureRelaxation(
                self.listings_df,  # Original unfiltered data
                target_threshold=self.min_listings_threshold,
                relaxation_step=5,
                max_relaxation=100
            )

            # Pass original user_input
            alternative_filtered_df, alternative_user_input, summary = self.feature_relaxer.get_relaxed_search(
                user_input
            )

            return alternative_filtered_df, alternative_user_input, summary

        except ImportError:
            if self.verbose:
                print("  ⚠️ FeatureRelaxation not available - skipping relaxation")
            return None, None, None
        except Exception as e:
            if self.verbose:
                print(f"  ⚠️ Error during relaxation: {e}")
            return None, None, None

    def _aggregate_districts(self,
                             filtered_df: pd.DataFrame,
                             listing_filters: List[Dict[str, Any]],
                             district_parameters: List[str]) -> pd.DataFrame:
        """Aggregate to district level using DistrictAggregator"""
        if self.verbose:
            print("STEP 3: AGGREGATING TO DISTRICT LEVEL AND MERGE")

        if filtered_df.empty:
            if self.verbose:
                print("  No data to aggregate")
            return pd.DataFrame()

        # Import here to avoid circular dependency
        from aggregator import DistrictAggregator

        if self.district_aggregator is None:
            self.district_aggregator = DistrictAggregator()

        # Aggregate and merge with district features
        final_df, agg_result = self.district_aggregator.aggregate_and_merge(
            filtered_df,
            self.districts_df,
            listing_filters,
            district_parameters,
            verbose=self.verbose
        )

        return final_df

    def _apply_topsis(self,
                      aggregated_df: pd.DataFrame,
                      user_input: List[Dict[str, Any]]) -> Optional[pd.DataFrame]:
        """Apply TOPSIS ranking using aggregated district dataframe"""
        if self.verbose:
            print("STEP 4: APPLYING TOPSIS RANKING")

        if aggregated_df.empty:
            if self.verbose:
                print("  No data to rank")
            return None

        try:
            # Import here to avoid circular dependency
            from topsis import TOPSIS_ranking_algorithm

            # TOPSIS takes the aggregated district dataframe
            self.topsis_ranker = TOPSIS_ranking_algorithm(
                aggregated_df,
                district_col='district_id'
            )

            # Apply ranking with default settings
            ranking_results = self.topsis_ranker.rank_districts(
                user_input,
                #normalization_method='vector',
                include_details=True,
                #apply_confidence_weighting=False  # Set to False since we're using pre-aggregated data
            )

            if self.verbose:
                print(f"  Ranked {len(ranking_results)} districts")

            return ranking_results

        except ImportError:
            if self.verbose:
                print("  ⚠️ TOPSIS ranking not available")
            return None
        except Exception as e:
            if self.verbose:
                print(f"  ⚠️ Error during TOPSIS ranking: {e}")
            return None

    def save_results(self, result: PipelineResult, output_dir: str = "."):
        """
        Save pipeline results to CSV files

        Args:
            result: PipelineResult object
            output_dir: Directory to save files
        """
        import os
        from datetime import datetime

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Save main results
        if result.topsis_ranking is not None:
            path = os.path.join(output_dir, f"topsis_ranking_{timestamp}.csv")
            result.topsis_ranking.to_csv(path, index=False)
            print(f"Saved TOPSIS ranking to {path}")

        if result.topsis_ranking_relaxed is not None:
            path = os.path.join(output_dir, f"topsis_ranking_relaxed_{timestamp}.csv")
            result.topsis_ranking_relaxed.to_csv(path, index=False)
            print(f"Saved relaxed TOPSIS ranking to {path}")

        # Save aggregated data
        path = os.path.join(output_dir, f"aggregated_districts_{timestamp}.csv")
        result.aggregated_df.to_csv(path, index=False)
        print(f"Saved aggregated districts to {path}")

        # Save summary
        path = os.path.join(output_dir, f"pipeline_summary_{timestamp}.txt")
        with open(path, 'w') as f:
            f.write(result.summary())
        print(f"Saved summary to {path}")



# if __name__ == "__main__":
#      # Define user input
#      user_input = [
#          {"priority": 1, "parameter": "price_euro", "value": 2000, "operator": "<="},
#          {"priority": 4, "parameter": "number_of_rooms", "value": 3, "operator": ">="},
#          {"priority": 3, "parameter": "surface_m2", "value": 50, "operator": ">="},
#          #{"priority": 3, "parameter": "nearest_dist_hospital", "value": 1, "operator": "<="},
#          {"priority": 4, "parameter": "bicycle_theft_cases_count", "value": None, "operator": ">"},  # District feature
#          {"priority": 5, "parameter": "graffiti_vandalism_cases_count", "value": 20, "operator": "<="}  # District feature
#      ]

#      # Create and run pipeline
#      pipeline = DistrictRankingPipeline(
#          listings_csv="data_droped_streets.csv",
#          districts_csv="district_level_aggregated_data (3).csv",
#          min_listings_threshold=20,
#          verbose=True
#      )

#      # Execute pipeline
#      result = pipeline.run(user_input)

#      # Access results
#      print("\n" + "=" * 60)
#      print("FINAL RESULTS")
#      print("=" * 60)

#      if result.topsis_ranking is not None:
#          print("\nTop 5 Districts (Original filters):")
#          print(result.topsis_ranking.head())

#      if result.topsis_ranking_relaxed is not None:
#          print("\nTop 5 Districts (Relaxed filters):")
#          print(result.topsis_ranking_relaxed.head())

#      print("\nAggregated District Data:")
#      print(result.aggregated_df.head())

#      # Save results
#      pipeline.save_results(result, output_dir="pipeline_results")