***

# District Recommendation Pipeline

This repository contains a modular and reproducible pipeline for recommending and ranking Berlin districts based on user-defined preferences for apartment listings and district features. The entire system is implemented with Python scripts and a Jupyter notebook, all located in a single main folder for simplicity.

***

### Project Structure

**All files (modules and data) are in the main project folder:**

- `pipeline.py` — Orchestrates the entire workflow.
- `input_parser.py` — Processes and maps user input parameters.
- `filter_executor.py` — Executes stepwise filtering by user-defined priorities.
- `relaxation.py` — Manages and applies relaxation to user constraints when needed.
- `aggregator.py` — Aggregates filtered data on the district level and merges features.
- `topsis.py` — Performs multi-criteria decision analysis (TOPSIS) for ranking districts.
- `pipeline_demo.ipynb` — Jupyter notebook interface for entering user requirements and running the pipeline interactively.
- `pipeline_demo_with_dashboard.ipynb` — Jupyter notebook interface for entering user preferences and running the pipeline, with interactive bar chart visualizations of district rankings.
- **Source CSV files:**
    - **district-level CSV:** Features and statistics for each district in Berlin.
    - **listing-level CSV:** All apartment listings and their details.
- `pipeline_results/` — Subfolder containing all pipeline output files, generated with run-specific timestamps.
- `images/` — Subfolder containing all diagrams.


***

### Flow Chart

![Block Diagram](images/block_diagram.png)

***

### Pipeline Data Flow

#### 1. **User Input Parsing** (`input_parser.py`)
   - User supplies multiple ranked filters on housing and district features (e.g., price, rooms, district crime rates).
   - Each input is mapped to either listing-level or district-level features according to source schema.

#### 2. **Filtering** (`filter_executor.py`)
   - Applies filters in sequential order of user-defined priority against the listing-level data.
   - If filtered results drop below a minimum threshold (e.g., fewer than 20 listings), proceeds to relaxation.

#### 3. **Constraint Relaxation** (`relaxation.py`)
   - Automatically and iteratively relaxes constraints until a sufficient number of listings remain or a preset level of relaxation is reached.

#### 4. **Data Aggregation** (`aggregator.py`)
   - Aggregates filtered apartment listings at the district level using mean or count aggregation as appropriate.
   - Merges resulting district summaries with selected district-level features from the district CSV.

#### 5. **Multi-Criteria Ranking** (`topsis.py`)
   - Applies the TOPSIS algorithm to score and rank districts using user-selected features.
   - Results in an ordered list of recommended districts.

#### 6. **Pipeline Control** (`pipeline.py`)
   - Orchestrates the complete execution: input parsing, filtering, relaxation, aggregation, and ranking.
   - Ensures all steps produce traceable and reproducible outputs.

#### 7. **Interactive Use**
   - `pipeline_demo.ipynb` — Provides a notebook interface for iterative experimentation, allowing users to set preferences and explore results interactively.
   - `pipeline_demo_with_dashboard.ipynb` — Enhanced notebook with interactive bar chart visualizations of district rankings and user inputs.

***

### Data Sources

- **district-level CSV:**  
  Contains attributes, statistics, and features for each of Berlin’s districts (e.g., demographics, amenities, public safety).
- **listing-level CSV:**  
  Contains all raw apartment listings (e.g., price, size, number of rooms, location).

These two files are required in the main folder as the input sources for each pipeline run.

***

### Outputs

Each time the pipeline is executed, it writes output files to the `pipeline_results` subfolder. Every output file is suffixed with a unique timestamp to ensure run-to-run reproducibility and historical tracking:

- **aggregated_districts_<timestamp>.csv:**  
  Aggregated district-level results, with merged listing and district features, used as the basis for ranking.
- **topsis_ranking_<timestamp>.csv:**  
  TOPSIS-based ranking of districts with original filter constraints.
- **topsis_ranking_relaxed_<timestamp>.csv:**  
  TOPSIS-based ranking using relaxed constraints, when insufficient listings led to relaxation.
- **pipeline_summary_<timestamp>.txt:**  
  Detailed plain-text execution log and summary (riginal and filtered listings counts, district-level aggregation info, filter status, relaxation info, TOPSIS ranking results, dataframe shapes).
- *All files are created per run; existing data is never overwritten.*

***

### Using the Pipeline

1. Use the current `district-level CSV` and `listing-level CSV` files in the main project folder.
2. Use `pipeline_demo.ipynb` to define user preferences and launch pipeline execution.
3. Once finished, review all results in `pipeline_results/`, where each file corresponds to the exact execution, identified by timestamp.

#### Example: Running the Pipeline
```python
# Example user input
user_input = [
    {"priority": 1, "parameter": "price_euro", "value": 1300, "operator": "<="},
    {"priority": 2, "parameter": "number_of_rooms", "value": 3, "operator": "<="},
    {"priority": 3, "parameter": "surface_m2", "value": 60, "operator": "<="},
    {"priority": 1, "parameter": "graffiti_vandalism_cases_count", "value": 0, "operator": "<="}  # District feature
]

# Run pipeline
from pipeline import DistrictRankingPipeline

pipeline = DistrictRankingPipeline(
    listings_csv="long_term_listings_features.csv",
    districts_csv="district_level_aggregated_data.csv",
    min_listings_threshold=20,
    verbose=True
)

# Execute pipeline
result = pipeline.run(user_input) 
```
***



### Notes

- Configuration, threshold, and ranking weights are easily adjustable in the respective Python files.
- The pipeline is suitable for both scripted and notebook-based execution, supporting reproducible and auditable recommendations.

***



## Feature Relaxation Algorithm Workflow

### Overview
The Feature Relaxation system provides intelligent parameter adjustment when user search criteria are too restrictive and don't return enough results. The system uses iterative complex relaxation that adjusts ALL parameters simultaneously until reaching the target number of listings.

### 1. FeatureRelaxation Class Structure
```mermaid
graph TD
    A["Start<br/>User input criteria"] --> B["Filter Dataset<br/>Apply original filters"]
    B --> C{Sufficient Results?<br/>Count >= 20 threshold}
    C -->|Yes| D["Return Original<br/>No relaxation needed"]
    C -->|No| E["Apply Relaxation<br/>Start iterative process"]
    
    E --> F["Initialize Parameters<br/>5% step, max iterations calculated"]
    F --> G["Start Iteration<br/>Process ALL features together"]
    
    G --> H["Calculate Percent<br/>iteration × 5%"]
    H --> I["Apply to ALL Parameters<br/>Simultaneous relaxation"]
    
    I --> J{Check Operator<br/>For each parameter}
    J -->|"<= or <"| K["Increase Maximum<br/>Allow higher values"]
    J -->|">= or &gt;"| L["Decrease Minimum<br/>Allow lower values"]
    J -->|"=="| M["Create Range<br/>Expand around value"]
    
    K --> N["Filter with New Values<br/>Test ALL relaxed params"]
    L --> N
    M --> N
    
    N --> O{Target Reached?<br/>Count >= 20 listings}
    O -->|Yes| P["Success<br/>Generate summary"]
    O -->|No| Q{Max Iterations?<br/>Reached limit}
    
    Q -->|No| R["Next Iteration<br/>Relax ALL features more"]
    Q -->|Yes| S["Best Effort<br/>Return what found"]
    
    R --> G
    P --> T["Return Results<br/>With explanation"]
    S --> T
    
    T --> U["End<br/>Relaxed criteria delivered"]
    
    style A fill:#e8f5e8
    style D fill:#e8f5e8
    style P fill:#e8f5e8
    style U fill:#e8f5e8
    style S fill:#ffe8e8
    style C fill:#fff3e0
    style O fill:#fff3e0
    style Q fill:#fff3e0
```


### Key Features:

### **Main Workflow:**
- **Initial Check**: Filter dataset with original user criteria
- **Decision Point**: If sufficient results → return immediately
- **Complex Relaxation**: Apply iterative relaxation to ALL parameters simultaneously

### **Iterative Complex Relaxation:**
- **5% Steps**: Gradually relax all parameters by 5% per iteration
- **Simultaneous Processing**: All parameters relaxed together (not individually)
- **Maximum 200 Iterations**: Up to 1000% total relaxation (configurable)
- **Operator-Aware**: Different relaxation logic based on operators

### **Parameter Relaxation Logic:**
- **<= / <**: Increase maximum values (weaken upper constraints)
- **>= / >**: Decrease minimum values (weaken lower constraints)  
- **==**: Create expanding range around exact values

### **Success Criteria:**
- **Target Reached**: Stop when listing count ≥ target_threshold (default 20)
- **Automatic Summary**: Generate description of all applied changes
- **Fallback**: Return best effort if max iterations reached

### **Key Advantages:**
- **No Funnel Effect**: Handles multiple constraints effectively
- **Balanced Relaxation**: All parameters adjusted proportionally
- **Predictable Results**: Guaranteed to find sufficient listings (if possible)
- **User-Friendly**: Clear explanations of what was changed and why

### How Relaxation Works:

### **Input Example:**
```python
user_criteria = [
    {"parameter": "price_euro", "value": 400, "operator": "<="},
    {"parameter": "number_of_rooms", "value": 3, "operator": ">="},
    {"parameter": "surface_m2", "value": 50, "operator": ">="}
]
```

### **Relaxation Steps:**
- **Iteration 1 (5%)**: price ≤ 420, rooms ≥ 2.85, surface ≥ 47.5
- **Iteration 2 (10%)**: price ≤ 440, rooms ≥ 2.7, surface ≥ 45
- **Continue until**: 20+ listings found

### **Result:**
- All parameters adjusted **simultaneously**
- **No funnel effect** (multiple constraints don't block each other)
- **Balanced compromise** between all user preferences

### Main Public Methods:

### 1. Primary Interface - get_relaxed_search()
```python
from relaxation import FeatureRelaxation

# Initialize relaxer
relaxer = FeatureRelaxation(
    dataset=listings_df,
    target_threshold=20,
    max_relaxation=1000
)

# Apply relaxation
filtered_df, relaxed_input, summary = relaxer.get_relaxed_search(user_criteria)
```

### 2. Enhanced Version - get_relaxed_search_with_smart_factor()
```python
# Auto-calculates optimal max_relaxation based on data
filtered_df, relaxed_input, summary = relaxer.get_relaxed_search_with_smart_factor(user_criteria)
```

### 3. Smart Parameter Calculation
```python
# Calculate optimal relaxation limits
smart_max = relaxer.calculate_smart_max_relaxation(user_criteria, safety_margin=2.0)
relaxer.max_relaxation = smart_max
```

### 💡 Why Two Relaxation Methods?

Both methods work, but they serve different purposes and use different optimization strategies:

### **Method Comparison:**

#### 1️⃣ **get_relaxed_search()** - Simple Method
- **Uses fixed parameters** that you specified when creating the object
- **max_relaxation** = exactly what you set (e.g., 500% or 1000%)
- **Predictable** - always same behavior
- **Fast** - doesn't spend time analyzing data
- **Direct control** - you decide the limits

#### 2️⃣ **get_relaxed_search_with_smart_factor()** - Smart Method  
- **Analyzes your data** before relaxation
- **Automatically calculates** optimal max_relaxation
- **Adaptive** - adjusts to query complexity
- **Intelligent** - considers data statistics
- **Auto-optimization** - finds best limits for you

### **When to use which:**

#### **Simple method is good when:**
- You **know your data** and understand what limits are needed
- Need **stability** - same behavior always
- **Speed is more important** than precision
- Working with **similar queries** repeatedly
- **Testing and debugging** - want consistent results

#### **Smart method is better when:**
- **Different types of queries** - from simple to very complex
- **Unknown data** - don't know what to expect
- **Maximum efficiency** is more important than speed
- **Users with varying preferences**
- **Production systems** - want automatic optimization

### **Real Example Comparison:**

```python
# Test with restrictive criteria (price ≤ 200€)
restrictive_criteria = [
    {"parameter": "price_euro", "value": 200, "operator": "<="},
    {"parameter": "number_of_rooms", "value": 3, "operator": ">="},
    {"parameter": "surface_m2", "value": 50, "operator": ">="}
]

# Simple method
relaxer = FeatureRelaxation(max_relaxation=500)
result1 = relaxer.get_relaxed_search(restrictive_criteria)
# Uses fixed 500% limit

# Smart method  
result2 = relaxer.get_relaxed_search_with_smart_factor(restrictive_criteria)
# Analyzes data → calculates 730% limit automatically
```

### **Key Difference:**
- **Simple method**: Uses your fixed `max_relaxation=500%`
- **Smart method**: Auto-calculated `max_relaxation=730%` based on data analysis

### **Result:**
Both found **20 listings** at **150% relaxation**, but smart method had **higher ceiling** (730% vs 500%) for more complex cases.

### **💡 Recommendation:**
- **For production pipeline**: Use **smart method** - it adapts automatically
- **For experiments/research**: Use **simple method** - gives more control
- **For unknown data**: Use **smart method** - optimizes based on actual data distribution

**The smart method is like "autopilot" that automatically finds optimal settings!** 🚀

## Configuration Options:

### **Basic Parameters:**
```python
FeatureRelaxation(
    dataset=df,
    target_threshold=20,      # Minimum results required
    relaxation_step=5,        # Percentage step per iteration
    max_relaxation=1000       # Maximum total relaxation (1000% = 10x)
)
```

### **Smart Calculation:**
- **Automatic Analysis**: Examines data distribution for each parameter
- **Safety Margins**: Applies 2-4x buffer for complex queries
- **Dynamic Range**: 300% - 2000% based on constraint difficulty

### Example Scenarios:

### **Scenario 1: Moderate Relaxation**
```
Original: price ≤ 600€, rooms ≥ 3, surface ≥ 50m²
Result: 35% relaxation → price ≤ 810€, rooms ≥ 2, surface ≥ 32m²
Found: 34 listings
```

### **Scenario 2: Aggressive Relaxation**
```
Original: price ≤ 200€, rooms ≥ 3, surface ≥ 50m²
Result: 150% relaxation → price ≤ 500€, rooms ≥ 0, surface ≥ 0m²
Found: 20 listings
```

### **Scenario 3: Smart Factor**
```python
# Automatically calculates needed relaxation
smart_relaxer = relaxer.get_relaxed_search_with_smart_factor(criteria)
# Uses data statistics to optimize parameters
```


***


# TOPSIS Algorithm Workflow

```mermaid
graph TD
    A["Start<br/>User preferences input"] --> B["Validate Input<br/>Check format & parameters"]
    B --> C{Valid Input?}
    C -->|No| D["Error<br/>Show message"]
    C -->|Yes| E["Prepare Matrix<br/>Extract user columns"]
    
    E --> F["Extract Parameters<br/>price, rooms, surface"]
    F --> G["Calculate Weights<br/>Convert priorities 1,2,3"]
    G --> H["Cost Benefit Types<br/>price=cost, rooms=benefit"]
    H --> I{Single District?}
    
    I -->|Yes| J["Return Single<br/>Score 100, Rank 1"]
    I -->|No| K["TOPSIS Steps<br/>5-step algorithm"]
    
    K --> L["Normalize<br/>Scale values 0-1"]
    L --> M["Apply Weights<br/>Multiply by priorities"]
    M --> N["Find Ideals<br/>Best and worst values"]
    N --> O["Calculate Distance<br/>Euclidean to ideals"]
    O --> P["Calculate Score<br/>Closeness coefficient"]
    
    P --> Q["Create DataFrame<br/>Districts with scores"]
    Q --> R["Sort by Score<br/>Highest to lowest"]
    R --> S["Add Rank<br/>1st, 2nd, 3rd place"]
    S --> T{Add Count?}
    
    T -->|Yes| U["Add Listings<br/>Number of apartments"]
    T -->|No| V{Confidence?}
    U --> V
    
    V -->|Yes| W["Apply Confidence<br/>Adjust by sqrt listings"]
    V -->|No| X{Details?}
    W --> Y["Rerank<br/>New order by confidence"]
    Y --> X
    
    X -->|Yes| Z["Add Values<br/>Show actual numbers"]
    X -->|No| AA["Final Results<br/>Complete ranking"]
    Z --> AA
    
    AA --> BB["End<br/>Ready for user"]
```

## Key Components:

### Input Processing:
- **Validate User Input**: Check format, parameters, operators, values, priorities
- **Prepare Decision Matrix**: Extract user-specified columns only
- **Calculate Weights**: Convert priorities to normalized weights
- **Determine Types**: Classify parameters as cost/benefit based on operators

### TOPSIS Algorithm Core:
1. **Normalize Matrix**: Vector or MinMax normalization
2. **Apply Weights**: Weight × Normalized values
3. **Calculate Ideal Solutions**: Best/worst values for cost/benefit criteria
4. **Calculate Distances**: Euclidean distance to ideal solutions
5. **Closeness Coefficient**: Relative proximity to positive ideal

### Output Processing:
- **Ranking**: Sort by TOPSIS scores
- **Confidence Weighting**: Adjust scores based on listings count (optional)
- **Details**: Add parameter values and analysis metadata (optional)

### Key Features:
- Uses **only user-specified parameters** (not all columns)
- **Priority-based weighting** system
- **Operator-aware** cost/benefit classification
- **Confidence weighting** based on data reliability
- Handles **single district** edge case
- **Comprehensive validation** and error handling



## TOPSIS Process Summary:

### **Step 1: Input Processing**
- Validate user parameters
- Extract only user-specified columns
- Calculate priority-based weights
- Determine cost/benefit types

### **Step 2: TOPSIS Algorithm**
1. **Normalize**: Scale all values 0-1
2. **Weight**: Multiply by user priorities  
3. **Ideals**: Find best/worst possible values
4. **Distance**: How far each district from ideal
5. **Score**: Relative closeness to best solution

### **Step 3: Output**
- Rank districts by TOPSIS score
- Optional: Apply confidence weighting
- Optional: Add detailed parameter values

### **Example Result:**
```
District    TOPSIS Score    Rank    Listings
11009009         100.0         1         12
11002002          93.5         2          8
11008008          90.1         3          5
```
# TOPSIS Workflow Documentation

## Overview
The TOPSIS (Technique for Order Preference by Similarity to Ideal Solution) system provides multi-criteria decision analysis for ranking districts based on user preferences and criteria. It calculates the relative closeness of each alternative to the ideal solution.

## How TOPSIS Works:

### **Core Concept:**
- **Ideal Solution**: Best possible values for all criteria
- **Negative Ideal**: Worst possible values for all criteria
- **Distance Calculation**: Measures how close each district is to ideal vs negative ideal
- **Ranking**: Districts closer to ideal and farther from negative ideal rank higher

### **TOPSIS Process:**
1. **Normalize** the decision matrix
2. **Apply weights** based on user priorities
3. **Identify ideal** and negative ideal solutions
4. **Calculate distances** to both solutions
5. **Compute relative closeness** scores
6. **Rank districts** by scores (higher = better)

## Usage in Pipeline:

### **1. Integration with Relaxation:**
```python
from pipeline import DistrictRankingPipeline

# User input with priorities
user_input = [
    {"priority": 1, "parameter": "price_euro", "value": 400, "operator": "<="},
    {"priority": 2, "parameter": "number_of_rooms", "value": 3, "operator": ">="},
    {"priority": 3, "parameter": "surface_m2", "value": 50, "operator": ">="},
    {"priority": 4, "parameter": "bicycle_theft_cases_count", "value": 0, "operator": "=="},
    {"priority": 5, "parameter": "graffiti_vandalism_cases_count", "value": 20, "operator": "<="}
]

# Pipeline automatically applies TOPSIS after filtering and aggregation
pipeline = DistrictRankingPipeline(
    listings_csv="listings.csv",
    districts_csv="districts.csv",
    min_listings_threshold=20
)

result = pipeline.run(user_input)
```

### **2. TOPSIS Parameters:**
```python
# Parameters used for TOPSIS ranking
topsis_params = ['price_euro', 'number_of_rooms', 'surface_m2', 
                'bicycle_theft_cases_count', 'graffiti_vandalism_cases_count']

# Weights derived from user priorities (lower priority = higher weight)
weights = [1.0, 0.5, 0.33, 0.25, 0.2]  # Normalized based on priorities

# Criteria types (benefit/cost)
criteria_types = ['cost', 'benefit', 'benefit', 'cost', 'cost']
```

### **3. Results Access:**
```python
# Access TOPSIS rankings
if result.topsis_ranking is not None:
    print("Top 5 Districts (Original filters):")
    print(result.topsis_ranking.head())
    
if result.topsis_ranking_relaxed is not None:
    print("Top 5 Districts (Relaxed filters):")
    print(result.topsis_ranking_relaxed.head())
```

## TOPSIS Output Format:

### **Ranking DataFrame Columns:**
- **district_id**: Unique district identifier
- **topsis_score**: Relative closeness score (0-100, higher = better)
- **rank**: Final ranking position (1 = best)
- **listings_count**: Number of listings in this district
- **price_euro**: Average price in the district
- **number_of_rooms**: Average number of rooms
- **surface_m2**: Average surface area
- **bicycle_theft_cases_count**: District-level crime statistic
- **graffiti_vandalism_cases_count**: District-level vandalism statistic

### **Example Output:**
```
   district_id  topsis_score  rank  listings_count  price_euro  number_of_rooms  surface_m2
0     11010010         83.73     1               5      420.50             2.2        65.4
1     11007007         65.00     2               8      445.25             2.1        58.3
2     11002002         54.85     3               3      380.67             2.0        52.1
```

## TOPSIS Scoring Logic:

### **Score Interpretation:**
- **80-100**: Excellent match - district closely matches user preferences
- **60-79**: Good match - district meets most criteria well
- **40-59**: Fair match - some compromises needed
- **20-39**: Poor match - significant deviations from preferences
- **0-19**: Very poor match - far from user requirements

### **Priority Weighting:**
```python
# User priorities are converted to weights
priority_1 → weight = 1.0    # Highest importance
priority_2 → weight = 0.5    # Half importance of priority 1
priority_3 → weight = 0.33   # One-third importance
priority_4 → weight = 0.25   # Quarter importance
priority_5 → weight = 0.2    # Fifth importance
```

### **Criteria Classification:**
- **Cost criteria** (lower is better): price_euro, crime statistics, distances
- **Benefit criteria** (higher is better): rooms, surface area, amenities

## Advanced Usage:

### **1. Custom TOPSIS Parameters:**
```python
# Manual TOPSIS calculation (advanced users)
from topsis_calculator import TOPSISCalculator

calculator = TOPSISCalculator()
scores = calculator.calculate(
    data=aggregated_districts,
    criteria=topsis_params,
    weights=custom_weights,
    criteria_types=criteria_types
)
```

### **2. Multiple Scenarios:**
```python
# Compare different relaxation scenarios
original_ranking = result.topsis_ranking
relaxed_ranking = result.topsis_ranking_relaxed

# Analyze ranking changes
ranking_comparison = compare_rankings(original_ranking, relaxed_ranking)
```

### **3. Sensitivity Analysis:**
```python
# Test different weight combinations
weight_scenarios = [
    [1.0, 0.8, 0.6, 0.4, 0.2],  # More balanced
    [1.0, 0.2, 0.2, 0.2, 0.2],  # Price-focused
    [0.5, 1.0, 0.8, 0.3, 0.3]   # Room-focused
]

for weights in weight_scenarios:
    scores = calculator.calculate(data, criteria, weights, types)
    print(f"Top district with weights {weights}: {scores.iloc[0]['district_id']}")
```

## Integration Points:

### **1. After Filtering:**
```
User Input → Listing Filters → Relaxation (if needed) → District Aggregation → TOPSIS Ranking
```

### **2. With District Features:**
- TOPSIS includes **both** listing-derived features (price, rooms, surface) 
- **AND** district-level features (crime, amenities)
- Seamless integration of multi-granularity data

### **3. Result Export:**
```python
# Save TOPSIS results
pipeline.save_results(result, output_dir="results")
# Creates: topsis_ranking.csv, topsis_ranking_relaxed.csv
```

## Performance Considerations:

### **Efficiency:**
- **Time Complexity**: O(n × m) where n=districts, m=criteria
- **Memory Usage**: Minimal - processes aggregated data only
- **Typical Performance**: <1 second for 10-20 districts

### **Scalability:**
- Handles 5-15 criteria effectively
- Works with any number of districts
- Performance scales linearly with data size

## Best Practices:

### **1. Priority Assignment:**
- Use **priority 1** for most important criteria
- Distribute priorities across **1-5 range**
- Avoid too many criteria with same priority

### **2. Criteria Selection:**
- Include **both** cost and benefit criteria
- Balance **listing-level** and **district-level** features
- Ensure criteria are **measurable** and **comparable**

### **3. Result Interpretation:**
- Consider **score differences** - small gaps may not be significant
- Check **input data quality** - outliers affect rankings
- Validate results with **domain knowledge**

## Troubleshooting:

### **Common Issues:**
1. **No TOPSIS ranking**: Check if sufficient listings after filtering
2. **All scores similar**: May need more discriminating criteria
3. **Unexpected rankings**: Verify criteria types (cost vs benefit)
4. **Missing district features**: Ensure proper data merging

### **Solutions:**
```python
# Debug TOPSIS input data
print("TOPSIS input columns:", result.aggregated_df.columns)
print("Data shape:", result.aggregated_df.shape)
print("Sample data:", result.aggregated_df.head())

# Check for missing values
print("Missing values:", result.aggregated_df.isnull().sum())
```

**TOPSIS provides objective, multi-criteria ranking that balances all user preferences simultaneously!** 🎯
